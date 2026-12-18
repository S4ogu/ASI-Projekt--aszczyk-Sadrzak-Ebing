# ADR-3: Dostarczanie modelu do usługi

- **Status:** proponowany
- **Sprint:** S4 (szkic; decyzja o dystrybucji modelu w Cloud Run pozostaje otwarta)
- **Autor:** Jan Ebing
- **Recenzent:** Mateusz Głowacki

## Kontekst

API musi wczytać pakiet modelu podczas startu, a nie pobierać go ponownie przy każdym
requestcie. Obraz API nie powinien zależeć od lokalnych danych ani zawierać sekretów.
W Sprincie 4 kontener działa lokalnie, a plik SQLite i pakiet modelu mogą być dostarczone
przez osobne mounty.

ADR-2 wskazuje `LightGBMXT_BAG_L1_FULL` jako model produkcyjny. Zapisane tam pomiary:

| Wielkość | Wartość | Skąd pochodzi |
|---|---:|---|
| Rozmiar wybranego pakietu modelu | 2,18 MB | `docs/adr/0002-wybor-modelu-predykcyjnego.md`, tabela porównawcza |
| Czas predykcji jednego wiersza | 6,626 ms | `docs/adr/0002-wybor-modelu-predykcyjnego.md`, tabela porównawcza |
| Pamięć po wczytaniu wybranego modelu | 24,9 MB | `docs/adr/0002-wybor-modelu-predykcyjnego.md`, tabela porównawcza |

Lokalny pakiet użyty do testu kontenera ma wersję `autogluon@68bbce9`; jego katalog waży
około 134,35 MB, a pomiar kontenera z limitem 512 MiB osiągnął 269,3 MiB. Te wartości
nie odpowiadają pakietowi wskazanemu w ADR-2, więc nie traktujemy lokalnego pakietu jako
potwierdzenia artefaktu produkcyjnego. Przed kolejnym wdrożeniem należy uzyskać i sprawdzić
pakiet zgodny z ADR-2.

## Rozważone opcje

1. Montowanie pakietu modelu jako katalogu tylko do odczytu przy uruchamianiu kontenera.
2. Kopiowanie pakietu modelu do obrazu API w czasie budowania.
3. Pobieranie pakietu z W&B podczas startu usługi.

## Decyzja

W Sprincie 4 obraz zawiera kod API i zależności, ale nie model. Lokalnie montujemy pakiet
modelu tylko do odczytu w ścieżce `/app/data/06_models/production`, zgodnej z domyślną
wartością `MODEL_PATH`. API używa istniejącego `load_model_package` i wczytuje model raz
podczas startu.

Ta decyzja dotyczy lokalnej pracy i testów Sprintu 4. Nie rozstrzyga jeszcze, czy w Cloud Run
model będzie częścią obrazu, czy będzie dostarczany przez inny mechanizm. Wybór dla chmury
zostanie uzupełniony w Sprintach 5-6 po sprawdzeniu sposobu budowania i wdrażania obrazu.

## Powiązana dokumentacja

Diagram lokalnego przepływu API, modelu i SQLite po Sprincie 4 znajduje się w
[dokumentacji architektury systemu](../architecture.md#stan-po-sprincie-4).

## Odrzucone alternatywy

- **Model kopiowany do obrazu:** każda zmiana modelu wymagałaby przebudowania obrazu, a
  artefakt byłby trudniejszy do wymiany niezależnie od kodu usługi. Opcja może być ponownie
  rozważona dla wdrożenia Cloud Run, gdzie mount lokalnego katalogu nie jest dostępny.
- **Pobieranie z W&B przy starcie:** wiąże start usługi z dostępem do sieci, poświadczeniami
  i dostępnością W&B. Nie jest potrzebne w lokalnym teście, w którym model jest już dostępny
  jako katalog.

## Konsekwencje

- Ten sam obraz API może być uruchomiony z różnymi pakietami przez zmianę mountu i `MODEL_PATH`.
- Model pozostaje poza obrazem, a lokalny pakiet jest montowany tylko do odczytu.
- Test lokalny zależy od obecności kompletnego pakietu modelu na hoście oraz zgodności jego
  bibliotek z zależnościami obrazu.
- Obecna lokalna kopia ma inne metadane niż model zatwierdzony w ADR-2; jej zależności, w tym
  tymczasowa zależność CatBoost, należy ponownie ocenić po uzyskaniu właściwego artefaktu.
- Dystrybucja modelu i sekretów dla Cloud Run pozostaje do decyzji w kolejnych sprintach.

## Historia

| Data | Zmiana |
|---|---|
| 18.12.2026 | szkic decyzji dla lokalnego kontenera Sprintu 4 |
