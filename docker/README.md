# docker/ — obrazy kontenerów

| Plik | Sprint | Kontrakt |
|---|---|---|
| `docker/api.Dockerfile` | S4 | obraz API bez Condy; wersje bibliotek modelu jak w treningu; port z `$PORT`; bez sekretów i modelu w obrazie |
| `.dockerignore` (katalog główny) | S4 | do obrazu nie trafiają dane, sekrety ani lokalne artefakty |
| `.env.example` (katalog główny) | S4, uzupełniany w S5 | nazwy zmiennych bez prawdziwych wartości |
| `docker/ui.Dockerfile` | S5 | obraz UI bez zależności ML |
| `docker-compose.yml` (katalog główny) | S5 | usługi `api`, `ui` i `db` (Postgres z nazwanym wolumenem), konfiguracja z `.env`, healthchecki |

Obraz API buduj z katalogu głównego repozytorium:

```powershell
docker build -f docker/api.Dockerfile -t asi-api .
```

Dockerfile celowo nie kopiuje modelu do obrazu. Przy lokalnym uruchomieniu podaj katalog
pakietu modelu przez wolumen w domyślnej ścieżce `/app/data/06_models/production`.
Przekaż `API_KEY` i pozostałe ustawienia przez środowisko lub lokalny plik `.env`, nigdy
przez Dockerfile. Port można nadpisać zmienną `PORT`.

Obecna lokalna kopia pakietu modelu wymaga CatBoost 1.2.10, dlatego ta zależność jest
tymczasowo instalowana w obrazie. Metadane tej kopii nie zgadzają się z modelem wybranym
w ADR-2. Po uzyskaniu właściwego artefaktu sprawdź jego `library_versions` i usuń zależności,
których ten model nie wymaga.

## Krok 13: SQLite na wolumenie

Z katalogu głównego repozytorium utwórz lokalny katalog na bazę. Jest ignorowany przez Git:

```powershell
New-Item -ItemType Directory -Force .local-data
$modelPath = (Resolve-Path .\data\06_models\production).Path
$dbPath = (Resolve-Path .\.local-data).Path
```

Uruchom API w trybie `sql`, montując model tylko do odczytu i katalog bazy jako bind mount:

```powershell
docker run --rm -d --name asi-api-sql-check `
  -p 8080:8080 `
  -e API_KEY=local-test-key `
  -e PORT=8080 `
  -e PERSISTENCE=sql `
  -e DATABASE_URL=sqlite:////app/.local-data/predictions.db `
  --mount "type=bind,source=$modelPath,target=/app/data/06_models/production,readonly" `
  --mount "type=bind,source=$dbPath,target=/app/.local-data" `
  asi-api
```

Uruchom wspólny smoke test API z hosta. Zmienne środowiskowe ustaw zgodnie z przykładem
w `scripts/README.md` (URL bazy na hoście wskazuje `.local-data/predictions.db`):

```powershell
python scripts/smoke_api.py
```

Smoke test sprawdza health, tryb persistence, kontrakt odpowiedzi `/predict` oraz zapis
nowego rekordu w SQLite. Katalog `.local-data` zawiera lokalny stan i nie może być commitowany.

## Krok 14: limit pamięci kontenera

Zatrzymaj i usuń poprzedni kontener (lokalna baza pozostaje w `.local-data`, poza kontenerem):

```powershell
docker stop asi-api-sql-check
docker rm asi-api-sql-check
```

Uruchom go ponownie z limitem 512 MiB:

```powershell
docker run --rm -d --name asi-api-sql-check `
  --memory=512m `
  -p 8080:8080 `
  -e API_KEY=local-test-key `
  -e PORT=8080 `
  -e PERSISTENCE=sql `
  -e DATABASE_URL=sqlite:////app/.local-data/predictions.db `
  --mount "type=bind,source=$modelPath,target=/app/data/06_models/production,readonly" `
  --mount "type=bind,source=$dbPath,target=/app/.local-data" `
  asi-api
```

Sprawdź `/healthz`, wykonaj poprawny request `POST /predict`, a następnie odczytaj zużycie
pamięci i sprawdź, czy kontener nie został zabity przez OOM:

```powershell
Invoke-RestMethod http://localhost:8080/healthz
docker stats --no-stream --format "Memory={{.MemUsage}} CPU={{.CPUPerc}}" asi-api-sql-check
docker inspect asi-api-sql-check --format "OOMKilled={{.State.OOMKilled}} MemoryLimit={{.HostConfig.Memory}}"
```

Zapisz limit i wynik pomiaru `docker stats`. Test przechodzi, jeśli API obsługuje request,
`OOMKilled` ma wartość `false`, a zużycie pozostaje poniżej limitu 512 MiB.

Na potrzeby Cloud Run obraz API budujemy jako `linux/amd64` (pre-flight w S5, wdrożenie w S6).
