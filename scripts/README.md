# scripts/

## Aktywne w Sprincie 1

| Skrypt | Rola |
|---|---|
| `download_data.py` | pobranie pełnych danych wybranego datasetu i odcisk SHA-256 |
| `make_ci_sample.py` | próbka CI `data/01_raw/sample.csv` |
| `check_env.py` | kontrola środowiska; `--autogluon` to pre-flight gotowości do Sprintu 3 |
| `check_dod.py` | raport Definition of Done (`--sprint 1`; kolejne sprinty dopiszą swoje punkty) |
| `check_metrics.py`, `project_status.py`, `run_notebook.py` | kroki CI |
| `build_issues.py` | generowanie `github_issues/` z `docs/sprints/` |
| `smoke_datasets.py` | narzędzie prowadzącej: smoke prawdziwych źródeł wszystkich datasetów |

## Smoke testy

| Skrypt | Sprint | Kontrakt |
|---|---|---|
| `smoke_test.py` | S3 | pobranie pakietu `production` z W&B → wczytanie w czystym procesie → predykcja 5 wierszy → sprawdzenie schematu odpowiedzi |
| `smoke_api.py` | S4 → S6 | `/healthz` → tryb persistence → `/predict` z tokenem → kontrakt odpowiedzi → nowy rekord w trybie `sql`; ten sam skrypt na kontenerze, na compose i na Cloud Run |

Przykład dla lokalnego kontenera z SQLite (PowerShell, z katalogu repozytorium):

Aktywuj środowisko projektu (`conda activate asi-ml`), które instaluje zależności API
i pakiet `asi-project` z `environment.yml`.

```powershell
$env:API_KEY = "local-test-key"
$env:API_BASE_URL = "http://localhost:8080"
$env:SMOKE_PERSISTENCE = "sql"
$env:SMOKE_DATABASE_URL = "sqlite:///./.local-data/predictions.db"
python scripts/smoke_api.py
```

W trybie `sql` URL bazy musi być dostępny z komputera, na którym uruchamiany jest skrypt.
W trybie `disabled` zmienna `SMOKE_DATABASE_URL` nie jest potrzebna. Oczekiwany tryb można
ustawić przez `SMOKE_PERSISTENCE` albo `--expected-persistence`.

Skrypt wdrożenia (`deploy.sh`, Sprint 6) znajdzie się w katalogu `deploy/`.
