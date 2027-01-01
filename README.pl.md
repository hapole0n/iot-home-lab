[English](README.md) | Polski

# iot-home-lab

![Mały dom od zachodu słońca do wpół do jedenastej. Lampa przy drzwiach i lampa w ogrodzie zapalają się według reguł, dziennik scen zapełnia się linia po linii, obok dwa zdjęcia prawdziwych przekaźników, wyłączony i włączony](docs/assets/banner.webp)

![Cztery reguły jednej lampy przy drzwiach. O 22:00:00 lampa się zapala i wychodzi człowiek z kapibarą, o 22:00:01 jest ciemno i widać tylko ich oczy. Program podaje nazwy obu reguł. Przy odwrotnej kolejności lampa świeci przez 23 i pół godziny](docs/assets/conflict.webp)

[![CI](https://github.com/hapole0n/iot-home-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/hapole0n/iot-home-lab/actions/workflows/ci.yml)
[![Licencja: MIT](https://img.shields.io/badge/licencja-MIT-000080)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11%2B-008080)

Jedna reguła zapala lampę przy drzwiach o 22:00, na spacer z psem. Druga o 22:00 uruchamia scenę "Good night", a ta scena lampę gasi. Na liście w aplikacji obie wyglądają niewinnie. Ten program czyta reguły z pliku tekstowego, przelicza cały rok w wirtualnym domu i podaje reguły, które sobie przeczą.

**Na filmie lampa zapala się o 22:00:00 i gaśnie o 22:00:01. Jeśli te same dwa polecenia przyjdą w odwrotnej kolejności, świeci przez 23 i pół godziny, i tak codziennie: 77,1 zamiast 10,8 kWh rocznie przy lampie 9 W.** Dom, reguły i lampa są wymyślone, a ich działanie zasymulowane. W roli psa występuje kapibara.

## Prawdziwe przekaźniki

![Pięć zdjęć dwóch białych przekaźników i telefonu, obróconych tak, że przekaźniki stoją w miejscu. Obok niebieskiej diody DUALR2 zapala się druga, czerwona, zielona albo żółtozielona, a na POWR2 po włączeniu czerwona](docs/assets/relays.webp)

W listopadzie 2026 nasza grupa uruchomiła w laboratorium systemów zarządzania budynkiem dwa przekaźniki Wi-Fi: Sonoff POWR2, który mierzy moc, i dwukanałowy DUALR2. Sterowaliśmy nimi z telefonu w aplikacji eWeLink: harmonogramem, timerami, pętlą czasową, scenami o zachodzie i wschodzie słońca, powiadomieniem i głosem. Ze zdjęć można odczytać, co znaczą diody na obudowach. Na DUALR2 druga dioda jest czerwona przy kanale 1, zielona przy kanale 2, żółtozielona przy obu. Na POWR2 czerwona znaczy włączony.

| | Co |
|---|---|
| Widziane na zajęciach | stany i diody obu przekaźników, harmonogram, dwa timery, cztery sceny ręczne i cztery automatyczne, dziewięć wpisów w dzienniku scen |
| Zmierzone na zajęciach | 232,41 V i 231,77 V, 0 W i 0 A, bo do wyjścia nic nie było podłączone |
| Obliczone | wschód i zachód słońca, wszystkie przebiegi wirtualnego domu, każda kWh na tej stronie |
| Założone | lampy 9 W i 6 W, grzejnik 1000 W, pralka w trzech krokach, sekunda między dwoma przełączeniami przekaźnika, 1,10 zł za kWh |

## Zajęcia odtworzone w programie

![Po lewej zdjęcie: oba przekaźniki i telefon, POWR2 włączony po harmonogramie z 15:12. Pod nim harmonogram i dwa timery. Po prawej lista scen i dziennik scen z dziewięcioma wpisami](docs/assets/telephone.jpg)

To pokazywał nasz telefon, ustawiony na język ukraiński. Najważniejsze rzeczy są opisane po angielsku w paskach pod oknami.

![U góry zrzuty ekranu i zdjęcia na osi czasu od 15:05 do 15:40, z harmonogramem o 15:12 i zachodem słońca o 15:26. Na dole dziennik scen obok dziennika wirtualnego domu, w prawdziwym brakuje dwóch powiadomień](docs/assets/class_log.png)

Reguły ze zrzutów ekranu są w pliku [examples/class.rules](examples/class.rules). W dzienniku widać osiem chwil, w których włączono POWR2, i w tych samych chwilach program naciska przycisk wirtualnego POWR2. Z reguł wynika wtedy wszystkie dziewięć wpisów dziennika. Chwili dodania "Power double off" nie ma na zrzutach. Godzina 15:36 pochodzi z tego samego dziennika. Wirtualny dom uruchamia też dwie sceny, których w dzienniku nie ma: "Notification" o 15:36:40 i 15:36:49. W tych samych sekundach zadziałała "Power double off", a obie sceny mają ten sam warunek, czyli włączenie POWR2. Ze zrzutów nie wynika, dlaczego powiadomienia brakuje.

W sprawozdaniu napisaliśmy, że nie mamy wyniku sceny "Sunset OFF". Teraz mogę podać, kiedy powinna była zadziałać. Słońce zaszło o 15:26:03. O 15:24 w aplikacji nie było jeszcze żadnej sceny automatycznej, o 15:30 "Sunset OFF" już była, a widoczna część dziennika zaczyna się o 15:31.

Program ma do naszych reguł trzy uwagi:

- "Schedule 15:12" codziennie włącza POWR2, ale kilka godzin wcześniej robi to już "Sunrise ON". Przez rok harmonogram uruchamia się 365 razy i niczego nie zmienia.
- Timer "wyłącz za 15 h 17 min" ma na zrzucie szary przełącznik. Odczytuję to jako stan wyłączony, a wtedy timer nigdy nie zadziała.
- "Power double off" wyłącza dwa kanały, których żadna inna reguła nie włącza. Działa dopiero wtedy, gdy ktoś naciśnie przycisk, tak jak my na zajęciach.

Ze scenami "Sunrise ON" i "Sunset OFF" lampa świeciłaby 4479 godzin w roku, wszystkie za dnia. Odwrotnie byłyby to 4273 godziny, wszystkie po ciemku. Nasze sprawozdanie już mówi, że oświetlenie zewnętrzne ustawia się właśnie w ten drugi sposób.

## Pięć błędów w jeden wieczór

Polecenie `homerules check examples/evening.rules` przelicza rok dla 13 reguł:

| Uwaga | Reguły | Co się dzieje |
|---|---|---|
| błąd, conflict | Bedtime + Dog walk | obie przełączają lampę przy drzwiach o 22:00, przez 365 dni kolejność decyduje, czy lampa będzie dalej świecić |
| błąd, order | Bedtime + Garden light | od 12 czerwca do 8 lipca lampa zapala się po porze snu zamiast przed nią |
| błąd, loop | Stairs saver + Never dark | jedna reguła gasi światło na schodach po 3 minutach, druga zapala je po 10 sekundach, i tak bez końca |
| ostrzeżenie, twice | Warm morning + Warm bathroom | ta sama reguła pod dwiema nazwami |
| ostrzeżenie, never | Guests | jej data już minęła |

Szósta linia to tylko informacja: "Washer ready" czeka, aż ktoś włączy pralkę. Poprawiony plik [examples/evening-fixed.rules](examples/evening-fixed.rules) nie ma błędów ani ostrzeżeń.

Przy założonej cenie lampa przy drzwiach kosztuje rocznie 11,83 zł w kolejności z pliku i 84,76 zł w odwrotnej. POWR2 mógłby to zmierzyć, ale na zajęciach jego wyjście było puste.

![Jeden dzień w czerwcu. Z błędami lampa w ogrodzie świeci całą dobę, lampa przy drzwiach przez sekundę o 22:00, a światło na schodach przełącza się co trzy minuty. Po poprawkach lampy świecą tylko wieczorem](docs/assets/day.png)

## Dlaczego w czerwcu lampa w ogrodzie nie gaśnie

![Rok 2027 na jednym obrazie, każda kolumna to doba od południa do południa. Żółte pole to lampa w ogrodzie. Do lata jest coraz krótsze, a od 12 czerwca do 8 lipca wypełnia całą dobę](docs/assets/year.webp)

"Garden light" zapala lampę godzinę i kwadrans po zachodzie słońca, "Bedtime" gasi ją o 22:00. Przez 338 dni w roku to się zgadza. W czerwcu słońce zachodzi w Lublinie tak późno, że zachód plus 1:15 wypada po 22:00. W te dni najpierw przychodzi "wyłącz", najwyżej pięć minut później "włącz", a następne "wyłącz" dopiero o 22:00 następnego dnia. Przez te 27 dni lampa świeci 647 godzin, przez pozostałe 338 dni razem 923.

Kto sprawdza reguły w grudniu, niczego takiego nie zobaczy. Dlatego program porównuje kolejność każdej takiej pary dla każdego dnia roku.

Wschód i zachód słońca liczy plik [sun.py](src/homerules/sun.py) według równań kalkulatora NOAA. Wszystkie 730 wschodów i zachodów z 2027 roku zostało porównanych z biblioteką PyEphem, która korzysta z innej teorii: największa różnica to 4,1 sekundy.

![Różnica między wzorem NOAA a PyEphem w sekundach, od minus 4,1 do plus 3,4](docs/assets/sun.png)

Dwie noce w roku mają osobne testy. 28 marca 2027 nie ma czasu od 2:00 do 3:00, więc reguła z godziną 2:30 uruchamia się o 3:30. 31 października godzina 2:30 zdarza się dwa razy, a reguła uruchamia się raz.

## Po zaniku zasilania

![Trzy mapy godzin i miesięcy. Z pamięcią "on" lampa w ogrodzie jest w złym stanie po większości przerw. Z pamięcią "last" tylko wtedy, gdy przerwa zakryje polecenie: po zakrytym "wyłącz" z 22:00 lampa świeci jeszcze 18 do 23 godzin, po zakrytym "włącz" jest ciemna przez 2 do 4 godzin](docs/assets/power_cut.png)

Po powrocie zasilania przekaźnik może być wyłączony, włączony albo w ostatnim stanie. Wirtualny dom przeszedł 288 przerw po dziesięć minut, a program dla każdej liczy, jak długo w ciągu następnej doby lampa w ogrodzie z poprawionego pliku jest w złym stanie. "Off" daje średnio 0,29 godziny, "on" 9,38, a "last" 0,88. "Last" wydaje się najlepsze, ale gdy przerwa zakryje polecenie z 22:00, lampa świeci do następnego wieczora, w czerwcu przez 23,2 godziny. W sprawozdaniu nie ma próby z zanikiem zasilania, więc nie wiem, jak zachowują się oba przekaźniki.

## Jak to działa

```mermaid
flowchart LR
    F[reguły w pliku tekstowym] --> P[parser]
    P --> A[wirtualny dom, kolejność z pliku]
    P --> B[wirtualny dom, odwrotna kolejność]
    S[wschód i zachód słońca] --> A
    S --> B
    A --> L[dwa dzienniki z całego roku]
    B --> L
    L --> C[sprawdzanie]
    P --> G[która reguła uruchamia którą] --> C
    C --> R[lista uwag]
```

Wirtualny dom ma kolejkę zdarzeń i zegar, który przeskakuje od jednego zdarzenia do następnego. Rok dla 13 reguł zajmuje około sekundy. Program sprawdza dzienniki, dlatego znajduje też polecenie ukryte w scenie, którą uruchomiła inna scena. Pętli szuka najpierw w tekście, a potem każdą wypróbowuje, bo wiele z nich kończy się samo.

Jedna linia pliku to jedna reguła:

```text
relay  porch   load 9 W   after-cut last   gap 1 s
scene  "Good night"                                  -> porch off, garden off
rule   "Porch at dusk"  at sunset                    -> porch on
rule   "Bedtime"        at 22:00 mon-fri             -> run "Good night"
rule   "Watering"       every 10m from 18:00 to 19:00 -> garden on, garden off after 4m
rule   "Stairs saver"   when stairs on for 3m        -> stairs off
rule   "Washer ready"   when washer below 5 W for 3m -> notify "The washer is ready"
```

## Uruchomienie

Potrzebny jest Python 3.11 lub nowszy.

```bash
git clone https://github.com/hapole0n/iot-home-lab
cd iot-home-lab
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .
homerules check examples/evening.rules
homerules day examples/evening.rules --from 2027-06-18
homerules run examples/class.rules --from 2026-12-01 --days 2
homerules cut examples/evening-fixed.rules garden
homerules sun 2027-06-21
```

Gdy `homerules check` znajdzie błąd, kończy się kodem 1, więc można go użyć w skrypcie. Do testów potrzebne jest `pip install -e ".[dev]"`, potem `pytest`.

Liczby z tej strony są w pliku [results.json](results.json), tworzy go `python tools/results.py` (też wymaga `".[dev]"`, bo używa PyEphem). Po `pip install -e ".[pictures,dev]"` można od nowa narysować obrazy: `python tools/charts.py`, `python tools/films.py draw`, `python tools/films.py webp` (potrzebny jest `img2webp` z pakietu libwebp). Filmy w pełnym rozmiarze są w [wydaniu](https://github.com/hapole0n/iot-home-lab/releases/tag/v1.0.0).

## Co poszło nie tak i co zmieniłem

| Co | Teraz |
|---|---|
| W pierwszej wersji przykładu lampa przy drzwiach świeciła cały wieczór. "Dog walk" niczego nie zmieniała i program uznał przykład z tej strony za zbędny | "Porch saver" gasi lampę o 21:30, jak zrobiłby to ktoś, kto oszczędza prąd |
| Jeden błąd dawał dwie uwagi: pętla na schodach była też konfliktem, a podwójna reguła była też zbędna | jeden błąd, jedna uwaga, sprawdza to test |
| Dwa zrzuty z timerami wyglądały jak timer dodany dwa razy. Zegar w rogu pokazuje 15:16 i 15:18, to ta sama lista | przykład podwójnej reguły jest w wymyślonym mieszkaniu, na zajęciach jej nie było |
| Wszystkie klatki filmu były naraz w pamięci, przy najdłuższym 526 MB, i system zatrzymał jeden z programów | każda klatka od razu trafia na dysk |
| Na zdjęciach nazwa producenta była zamalowana linia po linii i zostawały połówki liter | zamalowany jest cały nadruk na obudowach |

## Struktura

```text
src/homerules/   rules.py (plik tekstowy), engine.py (wirtualny dom), check.py (sprawdzanie), sun.py, powercut.py, classlog.py, cli.py
examples/        evening.rules, evening-fixed.rules, class.rules
data/            dziennik scen i oś czasu odczytane ze zrzutów ekranu
coursework/      dziesięć zrzutów ekranu i osiem części sprawozdania naszej grupy
tests/           testy
tools/           liczby, wykresy, filmy i zestaw do rysowania okien
```

## Ograniczenia

- Nie wiem, w jakiej kolejności prawdziwa aplikacja uruchamia dwie sceny z tej samej sekundy. Program sprawdza obie kolejności.
- Reguły znają przekaźniki, czas, słońce i moc. Nie ma czujników ruchu, ściemniaczy ani warunków połączonych słowem "i".
- Program nie naciska przycisków. Nie zauważy tego, co dzieje się dopiero po naciśnięciu przycisku w określonej chwili.
- Łańcuch reguł jest przerywany po 40 krokach. Dlatego na wykresie dnia światło na schodach kończy o 18:03, w prawdziwym domu przełączałoby się dalej.
- Horyzont jest płaski. Dom w dolinie widzi słońce później.

## O projekcie

Trzecie laboratorium z przedmiotu Systemy zarządzania budynkiem, studia magisterskie na Politechnice Lubelskiej, 30 listopada 2026. Grupa: Oleh Kropyva, Illia Lipsha, Ihor Paukov i Fedorchuk. Pakiet, sprawdzanie reguł i filmy powstały w grudniu 2026.

Pliki z `coursework/` trafiły do repozytorium w grudniu 2026, każdy commit ma datę swojego pliku. Wszystko inne ma datę dnia, w którym powstało. Na zdjęciach zamalowany jest nadruk na obudowach, nazwa producenta na ekranie telefonu, reklamy w aplikacji i dwie ikony na pasku stanu.

Inne laboratoria z tego samego przedmiotu: [cctv-planner](https://github.com/hapole0n/cctv-planner), [radio-433-lab](https://github.com/hapole0n/radio-433-lab), [zigbee-button-lab](https://github.com/hapole0n/zigbee-button-lab).

Kod jest na [licencji MIT](LICENSE). Nie obejmuje ona zdjęć, zrzutów ekranu i sprawozdania grupy. Czcionki są na licencji SIL Open Font License. Kontakt: mail@kropyva.com
