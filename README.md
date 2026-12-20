# GK2 Mod Manager v0.3.8

Centralny katalog, instalator i narzędzie diagnostyczne do Graveyard Keeper 2 na Windows. Nie jest modem BepInEx. Weryfikacja gry działa wyłącznie w trybie odczytu. Instalacje są uruchamiane tylko po wybraniu konkretnego pakietu i potwierdzeniu przez użytkownika. Nie wymaga dodatków do Pythona ani administratora. Internet jest potrzebny przy pobieraniu Pythona, zatwierdzonego pakietu lub sprawdzaniu aktualizacji. Nie uruchamiamy kodu z dowolnych repozytoriów ani nie pobieramy bibliotek gry.

## Uruchomienie

1. Zamknij grę (zalecane dla spójnego odczytu plików).
2. Pobierz [ZIP](https://github.com/sliferek2-cmyk/gk2_GK2-Mod-Manager/archive/refs/heads/main.zip) i wypakuj cały folder do `mody` w katalogu gry.
3. Uruchom **`GK2-Mod-Manager.cmd`**, aby otworzyć graficzny katalog modów. Jeżeli nie ma stabilnego Pythona 3.8+, skrypt zaproponuje instalację zweryfikowanego Pythona 3.14.11. Katalog gry jest wykrywany automatycznie po folderach nadrzędnych; można też przeciągnąć folder gry na CMD.
4. Wybierz pozycję z listy, przeczytaj opis i sprawdź status. Kliknij instalację, jeśli jest dostępna, lub **Pełna weryfikacja gry i duplikatów**. Przed instalacją wykonaj pełny backup i zamknij grę.
5. Raport tekstowy i JSON znajdziesz w podfolderze `raporty`. Nie nadpisujemy poprzednich raportów. Prześlij najnowszy raport do analizy po aktualizacji.

Po uruchomieniu `GK2-Mod-Manager.cmd` terminal jest potrzebny tylko do sprawdzenia Pythona i ewentualnej instalacji. Po wystartowaniu niezależnego procesu GUI terminal zamyka się automatycznie, a zamknięcie menedżera nie zostawia oczekującej konsoli. Błędy startu zapisują się w `raporty/uruchomienie-gui.log`. Jeżeli Tcl/Tk jest niedostępne, pojawi się komunikat z poleceniem uruchomienia trybu konsolowego.

Tryb konsolowy: `Sprawdz-mody.cmd --menu`. Bezpośredni raport: `Sprawdz-mody.cmd` (dotychczasowe argumenty pozostają zgodne). W tych trybach terminal nadal pozostaje dostępny do odczytu wyników. Terminal uruchomiony ręcznie przez użytkownika nie jest przymusowo zamykany.

```text
Graveyard Keeper 2/
├── GraveyardKeeper2.exe
├── GraveyardKeeper2_Data/
├── BepInEx/
└── mody/
    └── gk2_GK2-Mod-Manager-main/
        ├── GK2-Mod-Manager.cmd
        ├── Sprawdz-mody.cmd
        ├── Zainstaluj-Pythona.cmd
        ├── Zainstaluj-Pythona.ps1
        ├── entry.py
        ├── launcher.py
        ├── game_launch.py
        ├── gui.py
        ├── menu.py
        ├── packages.json
        ├── manager.py
        ├── climeta.py
        ├── catalog.json
        ├── reference.json
        └── raporty/
```

## Uruchamianie gry (0.2.1)

Kliknij **Uruchom grę** w prawym górnym rogu okna (obok Odśwież). Menedżer uruchomi `GraveyardKeeper2.exe` z wykrytego katalogu gry, z właściwym katalogiem roboczym, bez powłoki CMD i bez czekania na zakończenie gry. W trybie tekstowym wybierz pozycję Uruchom gre na końcu listy; dotychczasowe numery pakietów nie zmieniły się. Przycisk jest nieaktywny podczas skanowania, instalacji lub raportu. Przed startem sprawdzany jest proces gry; uruchomiony GOG Galaxy nie przeszkadza, a druga instancja gry jest blokowana, jeśli wykryto już działający proces. Zamknięcie menedżera nie kończy gry. Uruchomienie nie zmienia żadnego DLL ani konfiguracji i nie omija zabezpieczeń instalacji modów. Jest to bezpośredni start EXE, bez wymuszania uruchomienia przez klienta GOG lub Steam.

Testy: 8/8 lokalnych testów jednostkowych nowego modułu uruchamiania na symulowanych procesach Windows. Rzeczywisty start gry i wygląd przycisku na Windows wymagają sprawdzenia.

## Katalog modyfikacji

| Projekt | Funkcja | Typ |
|---|---|---|
| Smart Stock 0.1.7 (alpha) | Opał, węgiel, kłody oraz marmur do fabryki od poniżej 50% do pełna | BepInEx |
| Smart Porters 0.1.0 | Dostawy paczek zgodne z zamówieniami miasta | BepInEx |
| Global Stock Manager F6 0.1.5 (alpha) | Sortowanie ilości i nazw, rzeczywisty zapas, skalowalne F6 | BepInEx |
| City Shop Markers 0.1.3 (test) | Małe kolorowe ikony sklepów bez tła, osobne symbole budowniczego i browaru | BepInEx |
| Water Fix | Usunięcie problemu fioletowej wody | Patch DLL |
| QuickSave F5 v2 | Zapis bez konieczności snu | Patch DLL |
| GK2 Fixes v2 | Połączony QuickSave + Water Fix, jeden DLL | Patch DLL |
| Backup ZIP | Kopia gry i zapisów z kontrolą SHA-256 | Narzędzie |

Okno przedstawia wykryty wariant `Assembly-CSharp.dll`, liczbę grup duplikatów, listę modów, ich status i opis zaznaczonej pozycji. Stan ZAINSTALOWANY oznacza rozpoznane pliki lub wariant DLL, a nie potwierdzenie działania w grze. Pełny raport jest nadal dostępny niezależnie od instalacji. Od wersji 0.3.8 prawy panel wyświetla wyłącznie logo „inteligenty cmentarz” (PNG 720×240, proporcjonalnie pomniejszany), bez przycisków galerii i bez dostępu do plików gry. Wcześniej zapisany własny plik `manager-logo.png` nadal ma pierwszeństwo, a brak lub błąd własnego pliku powoduje powrót do wbudowanego logo. Manager nie odczytuje ani nie modyfikuje `GraveyardKeeper2_Data/StreamingAssets/SaveIcon.png`. Usunięto pobieranie screenshotów i wybór obrazu z interfejsu.

### Zabezpieczenia instalacji

- Menedżer rozpoznaje zainstalowane GUID-y pluginów, nazwę assembly, znane wersje i SHA-256 gry. Blokuje ponowną instalację rozpoznanego moda, niekanoniczne kopie, wykryte duplikaty oraz niezgodne wersje. Nie nadpisuje ani nie usuwa automatycznie istniejących DLL. Wyjątkiem w blokadzie starszych wersji jest świadomie zatwierdzona aktualizacja City Shop Markers lub Global Stock Manager z kopią i próbą przywrócenia (opisane niżej). BepInEx 5 i Harmony muszą być już dostępne dla pluginów.
- Nieznany SHA blokuje stare patche i pluginy wymagające dokładnego SHA. Menedżer nie próbuje omijać bramek. Water Fix na samodzielnym QuickSave v2 tworzy wariant połączony. Jeśli Water Fix już jest, instalacja samodzielnego QuickSave jest blokowana na rzecz GK2 Fixes. Nie nadpisujemy znanego działającego patcha innym, który usuwa jego funkcję. Przy zmianie starego DLL sprawdzamy też znane zależności Smart Stock i Smart Porters.
- `packages.json` wskazuje dokładny zatwierdzony commit każdego repozytorium i listę dozwolonych plików wraz z rozmiarem i identyfikatorem obiektu Git blob (SHA-1). Pobieranie tylko z `raw.githubusercontent.com` przy przypiętym commicie; żadnego uruchamiania przypadkowego ZIP-a lub aktualnego `main`. Pliki są sprawdzane przed zapisaniem i ponownie przed uruchomieniem. Nie uruchamiamy dodatkowych plików w lokalnym cache. Pierwsze pobranie wymaga internetu, później weryfikowany cache działa offline.
- Pakiety zapisujemy w `mody/_manager_pakiety`. Wybrany instalator uruchamiamy z nowego katalogu roboczego `mody/_manager_uruchomienia`, kopiując tylko zatwierdzone pliki. Udane operacje sprzątają katalog roboczy; nieudane zachowują go do diagnostyki. Raport i ponowny odczyt stanu nie potwierdzają testów w grze.
- Stare patche korzystają ze swoich oryginalnych generatorów, weryfikacji SHA-256 wejścia i wyjścia oraz kopii DLL. Jeżeli wymagają niezmodyfikowanego oryginału, powinien być on w `Managed/Assembly-CSharp.dll.original`, `Managed/Assembly-CSharp.original.dll` lub `mody/_kopie_dll/<SHA-256>/Assembly-CSharp.dll`. Nie szukamy dowolnych DLL na dyskach. Backup ZIP zachowuje dotychczasowe działanie i domyślną lokalizację `D:\GK2_Backups`; jeśli dysk D: nie istnieje, użyj ręcznie skonfigurowanego skryptu Backup ZIP.

### Dodawanie kolejnych modów

Nowy zatwierdzony projekt dodajemy do `packages.json` (identyfikator, opis, wersja, repozytorium, commit, rodzaj i manifest plików). W przypadku pluginu BepInEx dodajemy również GUID, wersję, wspierany SHA-256 i obserwowane metody w `catalog.json`. Menu tekstowe i GUI odczytują ten sam katalog; nie trzeba dopisywać nowych przycisków. Nowy typ instalatora lub inna strategia zgodności wymaga osobnego przeglądu kodu. Aktualizacja katalogu jest świadomą zmianą repozytorium menedżera, a nie automatycznym zatwierdzaniem najnowszego kodu. Od 0.3.0 Live Sync automatycznie pobiera zatwierdzony katalog z main; nadal nie uruchamiamy niezweryfikowanych commitów.

## Python — automatyczne przygotowanie środowiska

- Jeśli Python 3.8+ w stabilnym wydaniu już działa, niczego nie pobieramy ani nie instalujemy. Skrypt testuje interpreter i potrzebne moduły biblioteki standardowej; pomija pusty alias Microsoft Store.
- Jeśli go brakuje, skrypt prosi o zgodę, dobiera architekturę (x64, ARM64 albo x86) i pobiera przypiętą wersję **3.14.11** wyłącznie z `https://www.python.org/ftp/python/3.14.11/`. To oficjalne stabilne wydanie z 8.12.2026. SHA-256 sprawdzamy według [oficjalnej strony wydania](https://www.python.org/downloads/release/python-31411/), a podpis Authenticode musi być poprawny i pochodzić od Python Software Foundation.
- Po poprawnej weryfikacji uruchamiamy oficjalny instalator dla bieżącego użytkownika (`%LOCALAPPDATA%\Programs\Python\Python314`). Dodaje on interpreter do PATH użytkownika, nie do systemowego PATH. Nie usuwamy starych wersji, nie zmieniamy skojarzeń plików i nie instalujemy dodatkowych pakietów z internetu. Do pobrania służy systemowy Windows PowerShell, bez trwałych zmian jego polityki uruchamiania. W razie błędu pobierania, podpisu, sumy kontrolnej lub instalacji raport nie ruszy na niezweryfikowanym interpreterze.
- Po instalacji sprawdzamy nowy interpreter pod dokładną ścieżką i od razu otwieramy wybrany tryb (GUI, menu albo raport) — nie trzeba ponownie uruchamiać CMD, chyba że sam instalator wymaga restartu systemu.
- Możesz także uruchomić `Zainstaluj-Pythona.cmd`, aby przygotować Pythona bez wykonywania raportu. Działa według tych samych zasad i nie instaluje drugiej kopii, jeśli kompatybilny interpreter jest już dostępny.

Pierwsze pobranie wymaga połączenia z internetem. ZIP zawiera skrypty instalacyjne, a nie instalator EXE; przy każdej instalacji pobieramy oficjalny plik z ustaloną sumą kontrolną. Po przygotowaniu Pythona skanowanie i katalog działają offline. Nie pobieramy wersji beta ani losowych instalatorów. Przypiętą wersję i skróty należy aktualizować po sprawdzeniu kolejnego wydania bezpieczeństwa Pythona.

## Co sprawdzamy

- SHA-256 `Assembly-CSharp.dll`: oryginalna kompilacja 1.013.6.4038afd58a, Water Fix, QuickSave v1/v2 i warianty połączone. Inny skrót oznacza niezweryfikowaną bibliotekę, niekoniecznie nową aktualizację.
- Standardowe katalogi `BepInEx/plugins` i `BepInEx/patchers`: względne ścieżki, skróty DLL, nazwy assembly i rzeczywiste deklaracje `BepInPlugin` (GUID, nazwa, wersja) czytane z metadanych PE/CLI. Nie wykonujemy żadnego kodu DLL. Pliki nieodczytane/natywne są oznaczane. Sam ZIP lub kod w `mody` nie jest ładowanym pluginem.
- Duplikaty: ten sam GUID pluginu, identyczny SHA-256 DLL albo powtórzona nazwa assembly w tej samej kategorii ładowania. Powtórzenie nie przesądza, czy BepInEx uruchomi obie kopie; wymaga sprawdzenia. Nie skanujemy niestandardowych ścieżek loadera.
- Smart Stock 0.1.4 i Smart Porters 0.1.0: rozpoznanie GUID, wersji, opcji `Wlaczony` i wymaganego SHA gry. Znane wersje mają zamierzone wspólne trzy metody Porter, ale różne zakresy. Zgodny SHA nie dowodzi poprawnej konfiguracji czy braku innych patchy Harmony.
- 33 unikalne obserwowane nazwy metod (wszystkie przeciążenia danej nazwy) w czterech grupach: Smart Stock, Smart Porters, QuickSave F5 i Water Fix. Porównujemy skróty surowej sygnatury, flag i nagłówka/kodu IL, a także nowe nazwy metod pasujące do wzorców. Nie zawieramy kopii oryginalnej biblioteki.
- `BepInEx/LogOutput.log`: liczba warning/error/fatal, źródła i rozpoznane znaczniki uruchomienia obu naszych pluginów. Log może być z poprzedniego uruchomienia; przy dużym pliku analizujemy ostatnie 8 MiB. Nie kopiujemy surowych linii logu.
- Backup ZIP jest narzędziem zewnętrznym, nie patchem DLL. Raport nie ocenia jego działania ani kompletności kopii.

## Procedura po aktualizacji gry

1. **Przed** aktualizacją zamknij grę, wykonaj pełną kopię gry i zapisów za pomocą [Backup ZIP](https://github.com/sliferek2-cmyk/gk2_backupzip). Uruchom menedżer i zachowaj JSON. Zachowaj również oryginalny DLL (jeśli go masz) i poprzedni działający DLL poza repozytorium.
2. Zaktualizuj grę. Nie instaluj od razu starych patchy podmieniających `Assembly-CSharp.dll`. Nie omijaj bramek SHA-256 Smart Stock i Smart Porters.
3. Opcjonalnie zapisz oficjalną listę zmian w UTF-8 jako `Informacje-o-aktualizacji.txt` obok CMD. Narzędzie wyszuka słowa kluczowe związane z naszymi funkcjami i pokaże do 15 pasujących linii na grupę. Nie pobiera ani nie weryfikuje listy zmian online.
4. Uruchom ponownie `Sprawdz-mody.cmd`. Porównaj raporty. Na nieznanym SHA nie uznawaj żadnego moda za zweryfikowany.
5. Jeśli widać nowe/zmienione metody lub wzmiankę w changelogu, sprawdź odpowiednią funkcję w grze bez modów na kopii zapisu: F5, woda, zamówienia, opał, kłody z ziemi i z magazynu fabryki.
6. Dopiero po analizie zdecyduj, czy dostosować mod do nowego SHA, wyłączyć go, czy zachować. Menedżer nie usuwa, nie wyłącza ani nie instaluje modów bez świadomego wyboru i potwierdzenia użytkownika. Instalacja wybranego pakietu jest blokowana przy niezgodnym SHA albo wykrytych duplikatach.

## Własny wzorzec porównawczy

Domyślny `reference.json` powstał z wcześniej dostarczonego DLL o SHA-256 `7f8170ceee77ca3750aae1532a989f696742ecccb16491090dffb3f52099dfa4` (QuickSave v2 + Water Fix), obsługiwanego przez Smart Stock i Smart Porters. Zawiera skróty metod i listę obserwowanych nazw, nie kod gry. Dla analizy natywnych F5/wody najlepszy będzie wcześniejszy **czysty** DLL: zmiana względem zmodyfikowanego wzorca może oznaczać jedynie usunięcie starego patcha.

Możesz porównać nową grę ze starym DLL lub raportem JSON z wcześniejszego uruchomienia:

```cmd
Sprawdz-mody.cmd --reference "D:\Kopie\Assembly-CSharp.dll"
Sprawdz-mody.cmd --reference "raporty\GK2-20261212-120000-000000.json"
```

Opcja `--output` pozwala wybrać katalog raportów, a `--notes` wskazać plik changelogu. Możesz też uruchomić `py -3 manager.py --help`.

## Interpretacja i ograniczenia

**Nie da się potwierdzić równoważności funkcjonalnej samym hashem, nazwą metody ani listą zmian.** Zmiana numeracji tokenów metadanych może zmienić skrót przy zachowaniu zachowania metody. Niezmieniony skrót nie wyklucza zmian w wywoływanych metodach, tabelach wyjątków, danych balansu, zasobach Unity lub konfiguracji. Obserwowane nazwy to wybrane punkty kontrolne, nie pełna analiza całej gry. Nieznana/zmieniona metoda jest wskazówką do analizy. Brak wykrytych duplikatów nie oznacza braku konfliktów między różnymi modami. Raport nie bada aktywnych patchy Harmony w pamięci gry ani nie potwierdza, że DLL została załadowana. Zawsze zachowaj backup i wykonaj test natywny.

Raporty są lokalne. Zawierają względne ścieżki pluginów, metadane, skróty, nazwy metod i opcjonalnie linie z podanej listy zmian. Przejrzyj raport przed udostępnieniem. Nie przesyłaj prywatnych zapisów ani oryginalnych bibliotek do publicznego GitHub.

## Testy

Sprawdzono parser i wzorzec na dostarczonym `Assembly-CSharp.dll` z dokładnym SHA obsługiwanym przez oba mody. Testy jednostkowe: `py -3 -m unittest discover -s tests`. Weryfikacja rzeczywistego logu, duplikatu pliku i nieodczytanej DLL została wykonana na sztucznym układzie katalogów; nie zmieniono instalacji gry. Uruchomienie CMD, rozpoznawanie rzeczywistych DLL pluginów oraz nowa ścieżka pobrania i instalacji Pythona na Windows wymagają potwierdzenia przez gracza. Sprawdzono adresy i SHA-256 oficjalnego wydania oraz zgodność skryptów instalacyjnych statycznie; nie wykonywano instalacji Pythona na Windows. Nie publikujemy DLL gry ani testowych logów.

### Testy v0.2.0

13 testów jednostkowych zaliczonych (dotychczasowy skaner, katalog sześciu pakietów, zgodność wariantów DLL, odrzucanie zmienionych plików, cache, izolowany katalog roboczy, blokady duplikatów, brak BepInEx, ścieżki pakietów). Uruchomiono również graficzne okno Tk na sztucznym układzie katalogów z wcześniej dostarczonym DLL; wykryto wariant połączony i prawidłowo zablokowano powtórną instalację QuickSave/Water Fix. Nie testowano jeszcze uruchomienia instalatorów i pobierania screenów na Windows. Nie wykonano instalacji ani podmiany plików prawdziwej gry w środowisku testowym.

### Poprawka uruchamiania okna GUI

Dodano niezależny proces GUI bez konsoli (`CREATE_NO_WINDOW`) i pominięcie `pause` po udanym uruchomieniu graficznym. Zachowano tryby raportu, menu i instalacji Pythona. 17 testów jednostkowych zaliczonych (w tym 4 testy nowego mechanizmu startu z symulacją Windows API). Nie zmieniono wyglądu okna, katalogu pakietów ani mechanizmu zgodności. Faktyczne zamykanie konsoli w Windows wymaga potwierdzenia na komputerze gracza.

### City Shop Markers 0.1.1

Pakiet przypięty do poprawionej wersji moda. Naprawiono błędy kompilacji Harmony CS0619 oraz brak referencji do UnityEngine.UIModule.dll (CS0012, CS1070), zgłoszone podczas instalacji 0.1.0. Zgodność SHA-256 gry bez zmian. Wymagany ponowny test na Windows; nie potwierdzono jeszcze działania ikon w grze.

### City Shop Markers 0.1.2

Użytkownik potwierdził obecność znaczników w 0.1.1. Nowa wersja zachowuje ich pozycje i dodaje mniejsze piktogramy pixel art, przezroczystość oraz rozpoznawanie rodzajów sklepów. Nowy pakiet jest przypięty do konkretnego commitu wraz z rozmiarami i identyfikatorami blob. Aby zaktualizować, zamknij grę i przenieś wyłącznie folder `BepInEx/plugins/GK2.CityShopMarkers` poza katalogi ładowania BepInEx (np. do `mody/_kopie_pluginow`), zachowując konfigurację. Następnie wybierz instalację 0.1.2. Menedżer nie nadpisuje działających DLL. Nie potwierdzono kompilacji ani wyglądu nowej wersji na Windows. Nieznane typy sklepów używają neutralnego symbolu stoiska, a log moda pozwala dopasować dokładne identyfikatory.

### City Shop Markers 0.1.3

Wersja 0.1.2 działała na komputerze użytkownika: 11 znaczników i brak błędów wykonania w dostarczonym logu. Wersja 0.1.3 dodaje cegły dla budowniczego, beczkę dla browaru, zachowuje kufel dla tawerny i dopasowuje 11 potwierdzonych identyfikatorów sklepów. Odczyt metadanych zastąpiono cichą refleksją .NET z cache, by usunąć zbędne ostrzeżenia o polach. Rozmiar, przezroczystość, położenie i bramka SHA bez zmian. Menedżer wskazuje nowy przypięty commit i manifest. Wymaga ponownego testu kompilacji i mapy na Windows. Zamknij grę i GOG Galaxy, wybierz aktualizację 0.1.3 (automatyczna kopia opisana niżej) lub zachowaj kopię folderu `BepInEx/plugins/GK2.CityShopMarkers` ręcznie poza BepInEx.

### Automatyczna aktualizacja City Shop Markers

Menedżer rozpoznaje zatwierdzone starsze wersje 0.1.0, 0.1.1 i 0.1.2 z pojedynczym GUID-em `pl.mapshops.gk2` w kanonicznym folderze `BepInEx/plugins/GK2.CityShopMarkers`. Po wybraniu pozycji i potwierdzeniu **Aktualizuj wybrany mod** (przy zamkniętej grze i GOG Galaxy) pobiera i sprawdza nowy pakiet, sprawdza ponownie stan gry, a następnie przenosi stary folder do `mody/_kopie_pluginow/GK2.CSM012-<unikalny identyfikator>` (numer zależny od starej wersji). Nie wystarczy zmienić nazwy folderu wewnątrz `BepInEx/plugins`, ponieważ BepInEx skanuje podkatalogi. Konfiguracja i zapisy pozostają bez zmian. Poprzedni folder nie trafia do kosza, nie jest nadpisywany ani automatycznie usuwany.

Jeśli instalator nie powiedzie się lub weryfikacja nowego DLL nie potwierdzi instalacji, menedżer próbuje przywrócić starą wersję; ewentualny nieudany nowy folder przenosi do katalogu roboczego. Gdy przywrócenie nie jest możliwe (np. uruchomiono grę, pojawił się nieznany plik lub dostęp do folderu jest zablokowany), wyświetla lokalizację kopii i ostrzeżenie. Zachowano wszystkie blokady SHA, duplikatów, nieznanych wersji i dowiązań; folder zawierający dodatkowe pliki nie jest przenoszony automatycznie. Powyższy mechanizm przenoszenia całego folderu dotyczy tylko City Shop Markers; Global Stock Manager ma odrębną archiwizację pojedynczego DLL opisaną niżej. Przy publikacji kolejnej wersji należy świadomie uzupełnić `upgrade_from` w `packages.json` o zatwierdzoną starszą wersję. Nie zmieniono samego pluginu 0.1.3. Testy automatyczne aktualizacji obejmują kopię, przywracanie, blokady i pozostawienie konfiguracji; rzeczywisty test na Windows pozostaje konieczny.


### Global Stock Manager F6 0.1.0 (alpha)

Dodano [Global Stock Manager](https://github.com/sliferek2-cmyk/gk2_Global-Stock-Manager), przypięty do commitu `9fdee90e775c4b5ad403acb6d8c240d6c791a91e`. Po zamknięciu gry i GOG Galaxy wybierz **Global Stock Manager F6 (test)** w menu lub GUI, potwierdź instalację, a po wczytaniu zapisu jednoosobowego naciśnij **F6**. Kompilacja następuje lokalnie. Instalator nie podmienia DLL gry i odmawia instalacji na niezgodnym SHA. Poprzednią instalację z samodzielnego ZIP-a trzeba przenieść poza BepInEx przed instalacją z menedżera, zachowując konfigurację. Rozpoznawany GUID: `pl.gk2.globalstockmanager`; przełącznik konfiguracji: `General.Enabled`. Dodano obserwowane metody produkcji, zbierania i wędkarstwa do katalogu i wzorca. Kod źródłowy pochodzi z wcześniej przygotowanej paczki; nie przeprowadzono kompilacji C# ani testu rozgrywki. Testuj na kopii zapisu.

### Global Stock Manager F6 0.1.1 (optymalizacja)

Pakiet przypięty do commitu `c69a7d44f044b7703322c530f733924f8b75a6f7`. Zamiast skanowania wszystkich obiektów świata odczytuje indeks skrzyń gry; liczy tylko produkty objęte limitami, aktualizuje zmienione skrzynie oraz okresowo uzgadnia cache. Nie liczy ładunku zombie, ekwipunku gracza ani przedmiotów na ziemi. Aktualizacja: zamknij grę, przenieś folder `BepInEx/plugins/GK2.GlobalStockManager` poza `BepInEx`, pozostaw `BepInEx/config`, a następnie zainstaluj 0.1.1 z aktualnego menedżera. Nie uruchamiaj dwóch kopii pluginu. Nowe sygnatury API zweryfikowano statycznie na przekazanej bibliotece gry; kompilacja i pomiar FPS wymagają testu na Windows.

### Global Stock Manager F6 0.1.3 (dwupanelowy interfejs)

Pakiet przypięty do commitu `3d095bbd4e0f21c67064002cc0b384c36440e449`. Po lewej wyszukiwarka i lista produktów, po prawej szczegóły wybranego produktu, zapas w skrzyniach, pasek limitu i szybkie wartości. Kod produkcji, zakres liczenia oraz cache z 0.1.1 pozostają niezmienione. Aktualizacja: przy zamkniętej grze i GOG Galaxy wybierz **Aktualizuj wybrany mod**. Menedżer zarchiwizuje zatwierdzony stary DLL i zachowa `BepInEx/config` (szczegóły niżej). Nie instaluj wcześniejszej nieoficjalnej paczki 0.1.2. Zmieniono tylko katalogi, test oczekiwanej wersji i opis; kod uruchomieniowy menedżera bez zmian. Kompilacja C# i test wyglądu w Unity pozostają do wykonania na Windows.


### Automatyczna aktualizacja Global Stock Manager F6

Menedżer obsługuje aktualizację zatwierdzonych wersji 0.1.0, 0.1.1, 0.1.2, 0.1.3 i 0.1.4 do 0.1.5, także DLL z dawnego samodzielnego ZIP-a. Po wykryciu pojedynczego zgodnego pluginu przycisk zmienia się na **Aktualizuj wybrany mod**. Po potwierdzeniu, przy zamkniętej grze i GOG Galaxy, menedżer pobiera i weryfikuje przypięty pakiet, sprawdza ponownie wersję oraz stan DLL i przenosi tylko stary DLL do `mody/_kopie_pluginow/GK2.GlobalStockManager-<wersja>-<unikalny-id>/`, poza BepInEx. Nie trzeba już ręcznie przenosić folderu przy tych wersjach. Nie usuwa konfiguracji, pliku limitów TSV, zapisów ani innych pluginów. Przy nieudanej instalacji lub weryfikacji próbuje przywrócić stary DLL w jego pierwotnej lokalizacji, a nieudany nowy DLL zachowuje w katalogu diagnostycznym. Jeśli przywrócenie jest zablokowane, wskazuje lokalizację kopii i ostrzega, aby nie uruchamiać gry. Nadal blokuje duplikaty, niezatwierdzone/nowsze wersje, niezgodny SHA gry, dowiązania i zajęty docelowy DLL. Nowe wersje trzeba jawnie dopisywać w `upgrade_from`. Mechanizm archiwizacji bez zmian, aktualny przypięty pakiet moda to 0.1.5. Testy archiwizacji wykonano na sztucznych plikach DLL, bez uruchamiania gry.

Weryfikacja: 13 testów samodzielnego modułu archiwizacji i 7 testów symulowanej transakcji menedżera zaliczonych lokalnie; kod funkcji transakcji i walidacji katalogu porównano z kandydatem do publikacji. Symulowano instalator oraz inwentaryzację DLL; pełne testy GUI i instalacji na rzeczywistym Windows pozostają do wykonania.

### Global Stock Manager F6 0.1.4 (aktualny zapas przed ustawieniem limitu)

Pakiet przypięty do commitu `f4110058a4dc22ea3594f34eef1a16cf50b7b28f`. Wszystkie = rzeczy znajdujące się w skrzyniach, z ilością także bez limitu; Z limitem = ustawione limity, również przy zerowym stanie; Katalog = także rzeczy jeszcze nieposiadane. Filtr Tylko w zapasie działa niezależnie od limitów. Oddzielny pełny licznik zawartości skrzyń odświeża się tylko przy otwartym F6 co 3 sekundy lub po Odśwież. Kontrola produkcji nadal liczy tylko limitowane ID. Uchwyt w prawym dolnym rogu, przyciski −/+ i Reset umożliwiają zmianę skali okna i zapis preferencji. Aktualizację 0.1.3 -> 0.1.4 wykonuje przycisk Aktualizuj wybrany mod, z archiwizacją starego DLL i zachowaniem konfiguracji. 20 lokalnych testów archiwizacji i symulacji transakcji z wersją 0.1.4 zaliczono na sztucznych plikach. Nie zmieniono kodu uruchomieniowego menedżera. Kompilacja C#, sprawdzenie interfejsu Unity i FPS pozostają do wykonania na Windows.

### Global Stock Manager F6 0.1.5 (sortowanie)

Pakiet przypięty do commitu `45672c7897566935e2d72a09671faac336de600e`. Dodano cztery przyciski sortowania: Ilość ↓, Ilość ↑, A–Z i Z–A. Sortowanie uwzględnia rzeczywisty zapas w skrzyniach, nie limit; nie faworyzuje produktów z limitem. Kolejność zapamiętana w Panel.SortOrder. Aktualizuje się przy zwykłym odświeżaniu cache, bez dodatkowego skanowania skrzyń. Kod produkcji, skalowanie okna i hooki gry bez zmian. Automatyczna aktualizacja z 0.1.4 zachowuje limity i archiwizuje stary DLL. 20 lokalnych testów archiwizacji i symulacji transakcji z wersją 0.1.5 zaliczono na sztucznych plikach z zamockowanym instalatorem oraz metadanymi. Funkcje walidacji katalogu i transakcji odpowiadają kodowi menedżera. Kompilacja C# oraz test sortowania i wyglądu w Unity pozostają do wykonania na Windows.


### gk2_itemsarea 0.1.0 (alpha)

[Repozytorium](https://github.com/sliferek2-cmyk/gk2_itemsarea), przypięty commit `cf18c27e3e642a957665365e48a2d24c60c6d632`. Po instalacji podejdź na teren Inkwizycji w zapisie jednoosobowym, naciśnij F8, wybierz strefę docelową i strefy z magazynami, zamknij panel i ponownie otwórz budowę. Mod rozszerza natywne listy dostępnych magazynów na tej samej mapie, tylko w zaznaczonych aktywnych strefach. Ręczne stanowiska obsługiwane przez lokalnego gracza też korzystają z tej listy, jeśli używają GetCraftableMultiInventory. Wykluczono co-op, przenośniki, zombie, nieudostępniane magazyny i handel. Nie modyfikuje zapisów ani DLL gry. Konfiguracja w BepInEx/config/pl.gk2.itemsarea.cfg. Nie trzeba zmieniać Global Stock Managera F6. Dodano 21 obserwowanych metod do katalogu i wzorca z dostarczonego DLL, w tym 2 punkty Harmony. Nie zmieniono kodu uruchomieniowego menedżera. Kompilacja C# i test gry na Windows wymagane; konkretne ID stref Inkwizycji należy wybrać w grze, a nie zgadywać.


### gk2_itemsarea 0.1.1 (czytelne strefy budowy)

Pakiet przypięty do commitu `710b913c468e76ddc41bf49aee5e1e0e69e33c95`. F8 domyślnie pokazuje tylko strefy z aktywnym zwykłym stołem budowy, rozpoznane przez natywne powiązania builderId i TryGetNearestBuilderWorldZone. Nazwy uproszczone, aktualna strefa [TU], liczba magazynów. Opcjonalnie można wyświetlić pozostałe strefy i ID techniczne; wcześniejsze połączenia, także ukryte przez filtr, pozostają aktywne. Funkcje udostępniania materiałów bez zmian. Dodano automatyczną aktualizację kanonicznego DLL 0.1.0 -> 0.1.1 z archiwizacją do mody/_kopie_pluginow/GK2.ItemsArea-0.1.0-<id> i próbą przywrócenia po błędzie, bez zmian konfiguracji. Rozszerzono wyłącznie jawnie zatwierdzony mechanizm archiwizacji pojedynczego DLL. 26 lokalnych testów archiwizacji i symulacji transakcji (6 dla ItemsArea) zaliczonych, na sztucznych plikach i z zamockowanym instalatorem/metadanymi. Funkcje walidacji i transakcji porównane z testowanym kodem. Kompilacja C# i test listy w grze do wykonania.


### gk2_itemsarea 0.1.2 (Fabryka)

Pakiet przypięty do commitu `ae17fb2f08782c21bb705ecd452baa184a2cf8fa`. Zmieniono wyłącznie etykietę strefy conveyor z Przenośniki na Fabryka oraz numer wersji. Klucze stref, konfiguracja i mechanizm współdzielenia magazynów bez zmian. Zatwierdzono aktualizację z 0.1.0 i 0.1.1. Kod uruchomieniowy menedżera bez zmian. Zaktualizowano oczekiwaną wersję w testach; nowej kompilacji i testów gry nie wykonano.


### Smart Stock 0.1.5 — szopa na węgiel

Pakiet przypięty do commitu `2cfc554ac9072651c1900049ff0973c2b1f889de`. Dodano węgiel do istniejących lokalnych zleceń dostaw opału; ten sam natywny DeliveryOrder i wspólna funkcja rozładunku. 1 coal -> 20 fire po sprawdzeniu rzeczywistej receptury szopy w danych gry. Źródła: lokalne dostępne skrzynie i opcjonalnie fizyczny dostęp `_TOP` do składu fabryki, tylko gdy natywne powiązanie i korzeń ekwipunku zostaną potwierdzone. Nie dodano hooków ani tras między strefami. Dotychczasowe moduły kłód i ograniczeń Porter bez zmian. Opcja Wegiel domyślnie true. Aktualizacja 0.1.4 -> 0.1.5 archiwizuje kanoniczny stary DLL w mody/_kopie_pluginow/GK2.SmartStock-0.1.4-<id> i zachowuje konfigurację. Rozszerzono wyłącznie jawnie zatwierdzoną politykę archiwizacji. 6/6 testów lokalnych modułu archiwizacji na sztucznych DLL, w tym przywracanie i zachowanie innych polityk. Dodano test statusu i odciski pięciu metod balansu/receptur z dostarczonego DLL; pełne testy menedżera, kompilacja C# i dostawa w grze pozostają do wykonania. Nie potwierdzono obecności dostępu TOP do węgla w konkretnym zapisie gry.


### Gildia Zombiaków F7 (0.1.1 alpha)

Niezależny panel odczytu zombie, bez zmian AI i zapisów. Zobacz [instrukcję, ograniczenia i testy](Gildia-Zombiakow.md). Poziom i kompletność stanów wymagają testu w grze.


## Live Sync — 0.3.0

Jednorazowo pobierz nową wersję Managera (ZIP main). Przy każdym starcie GUI i menu tekstowego Live Sync sprawdza aktualny commit main tego repozytorium, pobiera z niego spójne packages.json i catalog.json oraz listę publicznych, niearchiwalnych repozytoriów właściciela sliferek2-cmyk o nazwach gk2_. Przycisk **Live Sync • GitHub** pozwala ponowić sprawdzenie bez zamykania Managera. Zwykłe Odśwież ponownie sprawdza stan lokalnej gry. Nowe repo bez zatwierdzonego manifestu jest widoczne na liście, ale instalacja jest zablokowana. Publikacja nowego zatwierdzonego moda wymaga dodania go do obu katalogów na GitHubie; użytkownik nie pobiera ponownie Managera.

Cache live-sync-cache.json jest aktualizowany atomowo dopiero po walidacji obu katalogów oraz listy repozytoriów. Przy awarii sieci, limicie API lub błędnym katalogu używany jest ostatni poprawny cache, a bez niego katalog wbudowany. Nie nadpisujemy lokalnych plików katalogu ani kodu Managera. Wszystkie instalowane pakiety pozostają przypięte do konkretnego commitu i sprawdzanych blobów; samo odświeżanie niczego nie instaluje. Zatwierdzony w GUI wybór ma dodatkowy skrót wiążący go z pakietem i katalogiem: zmiana pomiędzy kliknięciem a uruchomieniem instalatora blokuje operację.

**Aktualizuj wszystkie zatwierdzone** dotyczy tylko zainstalowanych pluginów, dla których istnieje bezpieczna, wcześniej zdefiniowana polityka upgrade_from. Lista i wersje wymagają jednego potwierdzenia; operacje są sekwencyjne i zatrzymują się na pierwszym błędzie, z istniejącymi kopiami i rollbackiem. Nowych modów nie instaluje zbiorczo. Prywatne repozytoria nie są automatycznie wykrywane; Live Sync nie przechowuje tokenów. Katalog dla innego builda gry lub nowych wariantów DLL, nowy typ instalatora czy nowa strategia aktualizacji nadal wymagają osobnej aktualizacji kodu Managera. Żadne zmiany plików gry podczas synchronizacji.

Gildia Zombiaków F7 znajduje się w katalogu jako test 0.1.2 (imię nadane przy wskrzeszeniu, z odczytem wymagającym sprawdzenia); ograniczenia poziomów i stanów pracy opisuje Gildia-Zombiakow.md.

### Gildia Zombiaków 0.1.1 — poprawka instalatora

Po zgłoszeniu CS2007 przy instalacji na Windows zmieniono kodowanie pliku odpowiedzi CSC i logu z UTF-7 na UTF-8. Wersja pluginu bez zmian; nowy manifest wskazuje poprawiony commit, dzięki czemu Live Sync pobiera nową paczkę. Nie trzeba aktualizować samego Managera 0.3.0. Kompilację na Windows należy ponowić.

### Gildia Zombiaków 0.1.2 — poprawki kompilacji

Log z poprawionego instalatora potwierdził dotarcie CSC do kodu C#. Poprawiono dwa CS0104 (System.Object.ReferenceEquals) i CS0108 (guildEnabled). Zachowano UTF-8, konfigurację, funkcje i dotychczasowe UI; stylizowane UI z makiety nie zostało jeszcze wdrożone. Manager archiwizuje zatwierdzone 0.1.0/0.1.1. Ponowna kompilacja na Windows i weryfikacja odczytów w grze pozostają konieczne.

### GK2 Mod Manager 0.3.1 — lokalny SaveIcon.png

Domyślny obraz panelu „ŚWIAT GRAVEYARD KEEPER 2” jest wczytywany bezpośrednio z lokalnych plików gry, bez dostępu do internetu. Brak lub uszkodzenie PNG nie blokuje Managera. Pozostałe opcje podglądu i Live Sync pozostają dostępne. Zmiana dotyczy kodu Managera, a nie katalogu modów, więc tę wersję należy pobrać jednorazowo. Testy nowego modułu obejmują rzeczywiste wczytanie PNG przez Tk, zachowanie proporcji, brak zmian pliku i błędne ścieżki; nie testowano całego GUI na Windows ani konkretnego pliku gry użytkownika.

## Manager 0.3.2 — aktualizacje samego programu

W GUI przy starcie i po Live Sync sprawdzany jest osobny manifest `manager-release.json`. W razie nowszej wersji przycisk **Manager X.Y.Z — aktualizuj** pozwala ją zatwierdzić. Przycisk **Aktualizacje Managera** ponawia sprawdzenie. Przed aktualizacją zamknij pozostałe okna Managera. Pobieranie odbywa się z przypiętego commitu właściciela, z weryfikacją rozmiarów i identyfikatorów git blob; nie pobieramy dowolnego ZIP-a ani nie wykonujemy kodu instalatora. Dopiero po sprawdzeniu wszystkich plików tworzona jest kopia w `raporty/kopie_managera/`, a następnie wymieniane są pliki Managera. Zapisy, DLL gry, konfiguracje, lokalne raporty, cache Live Sync i pakiety modów nie są nadpisywane przez updater. W razie błędu zapisu mechanizm próbuje przywrócić poprzednie pliki. Po sukcesie Manager uruchamia się ponownie. W razie przerwania procesu lub awarii zasilania zachowana kopia `oryginaly` i `manifest.json` umożliwiają ręczne odzyskanie plików; nie jest to transakcja odporna na awarię zasilania. Nowe wersje publikuje się przez zmianę `manager_version.py`, utworzenie commitu kodu i publikację osobnego manifestu wskazującego jego hash i listę plików. Live Sync modów pozostaje niezależny. Nie ma podpisu kryptograficznego wydania niezależnego od zaufania do repozytorium. Obowiązuje jawna zgoda użytkownika. Wersja 0.3.2 wymaga jednorazowego pobrania Managera; kolejne zgodne wydania będzie można pobierać z GUI. Nie testowano jeszcze pełnego restartu na Windows.

### Gildia Zombiaków 0.1.3 — stylizowane UI F7

Ozdobny, nieprzezroczysty panel z osadzonymi ilustracjami ról, złotymi ramkami, kolorami statusów, skalowaniem i przewijaniem. Odczyt kluczy zombie_name_* przez natywną lokalizację, bez wymyślania nazw. Test kompilacji i wyglądu w grze konieczny; poziomy i nieznane stany pozostają do rozpoznania. Aktualizacja z 0.1.0, 0.1.1 lub 0.1.2 przez Managera.

### Gildia Zombiaków 0.1.4 — filtry, sortowanie, statusy i czerwone czaszki

Wyszukiwanie imion i dokładnej liczby czerwonych czaszek, klikane nagłówki A–Z/Z–A i rosnąco/malejąco, reset sortowania, wyjaśnione statusy „Brak operacji” i „Brak odczytu stanu”. Poziom nie jest już odczytywany z ogólnych pól Level: tylko jawne pola liczby czerwonych czaszek, bez białych i bez zgadywania. Brakujące lub sprzeczne odczyty są oznaczane —. Dodatkowa diagnostyka w logu; dokładne pole czerwonych czaszek wymaga potwierdzenia na właściwym DLL lub logu z gry. Nie zmieniono stylizowanej grafiki ani rejestru. Aktualizacja z 0.1.0–0.1.3. Kompilacja/odczyty w grze do potwierdzenia.

### Gildia Zombiaków 0.1.5 — wykrywanie aktywnej produkcji

Rzemieślnik może pracować w miejscu. Mod odczytuje teraz przypisaną konkretnemu zombiakowi natywną recepturę CraftComponent (rozpoczęta/niezakończona, wstrzymanie, oczekiwanie), a nie tylko ruch. Sam przydział stanowiska nie wystarcza do potwierdzenia pracy. Dodatkowe wpisy diagnostyczne w logu. UI i czerwone czaszki bez zmian. Aktualizacja z 0.1.0–0.1.4. Test kompilacji i produkcji na Windows pozostaje konieczny.

## Manager 0.3.3 — Zombie Engineer F9 (0.1.3 alpha)

Nowy osobny mod [Zombie Engineer](https://github.com/sliferek2-cmyk/gk2_zombiinzyn): uproszczone rekomendacje, składniki bieżącej receptury, lokalny zapas i limity F6. Kod przypięty do commitu i sprawdzany przez hash blob oraz rozmiar. Nie zastępuje Gildii F7. Po aktualizacji samego Managera do 0.3.3 wykonaj Live Sync; starsze wersje Managera mogą odrzucić nowy katalog, ponieważ nie znają polityki aktualizacji F9. Aktualizacja F9 z 0.1.0–0.1.2 archiwizuje wyłącznie kanoniczny DLL i zachowuje konfigurację. Kompilacja i test w grze na Windows wymagane.

## Live Sync • Zombie Engineer F9 0.4.1 alpha

Zrób kopię zapisu, zamknij grę i GOG Galaxy. W Managerze 0.3.3 lub nowszym kliknij **Live Sync • GitHub**, wybierz **Zombie Engineer F9 (alpha)** i kliknij **Aktualizuj wybrany mod**. Obsługiwane są wersje 0.1.0–0.1.3, 0.2.0, 0.3.0 i 0.4.0. Manager zachowuje konfigurację i przenosi poprzedni DLL do `mody/_kopie_pluginow/`.

[Wersja 0.4.1](https://github.com/sliferek2-cmyk/gk2_zombiinzyn/tree/c01d8f869df1b44cd842df50ae93ff0954938eae) pokazuje w **F9 → Wybór inżyniera** imię z gry, zawód, strefę, stanowisko i stan każdego zombiaka. Wybrany inżynier jest pierwszy wśród wyników. Listę możesz sortować po imieniu, strefie lub zawodzie. Wyszukiwarka rozpoznaje kilka słów, np. `dom dostawca`, a także fragment identyfikatora. Opcja **Pokaż ID** przywraca szczegóły techniczne.

Ustawienia dostaw i przetwarzania liści z 0.4.0 zostają zachowane. Przy pierwszej instalacji przetwarzanie jest wyłączone. W grze jednoosobowej wyznacz inżyniera w **F9 → Wybór inżyniera**, następnie otwórz **F9 → Nadwyżki**, zaznacz **Przetwarzaj liście w tle** i kliknij **Zapisz ustawienia**.

- Wybierz zapas liści (domyślnie 500) lub próg z F6. Brak aktywnego dodatniego limitu liści wstrzymuje przetwarzanie w trybie F6.
- Ustaw proporcje partii i limity dla węgla, torfu i czystego papieru. Gdy kolejna partia przekroczyłaby limit, inżynier przechodzi do pozostałych produktów. Aktywne limity F6 nadal obowiązują.
- Dostawcy obsługują własną strefę, a tragarze mogą dostarczać składniki między strefami jednej mapy. Obie funkcje pozostają dostępne niezależnie od przetwarzania liści.

## Manager 0.3.4 — stałe miejsce na przyciski instalacji

Opis wybranego moda zawija się do szerokości panelu i ma własne przewijanie. Oba rzędy przycisków pod opisem zachowują pełną wysokość. Przy małej wysokości okna i dużych czcionkach Manager chowa ozdobny nagłówek, aby zostawić miejsce na listę modów. Ścieżka do gry pozostaje widoczna.

W wersji 0.3.3 zamknij dodatkowe okna Managera i kliknij **Live Sync • GitHub**. Po zakończeniu sprawdzania kliknij **Manager 0.3.4 — aktualizuj** i potwierdź restart. Aktualizacja interfejsu nie wymaga ponownej instalacji modów.

## Live Sync • GK2 Honey 0.1.0 alpha

[GK2 Honey](https://github.com/sliferek2-cmyk/gk2_honey) dodaje automatyczny zbiór miodu i wosku w winnicy. Ogrodnik z łopatą sprawdza ule, gdy jest na stanowisku i gra nie przydzieli mu pracy przy uprawach. Plony trafiają do wspólnych skrzyń winnicy. Mod działa samodzielnie w grze jednoosobowej i uwzględnia limity aktywnego Global Stock Managera F6.

Zrób kopię zapisu, zamknij grę i GOG Galaxy. Wybierz **Live Sync • GitHub → GK2 Honey (alpha) → Zainstaluj wybrany mod**. Wymagane są BepInEx 5, HarmonyX oraz QuickSave v2 + Water Fix (GK2 Fixes). Zbiór jest domyślnie włączony. Ustawienia znajdziesz w pliku `BepInEx/config/pl.gk2.honey.cfg`.

## Manager 0.3.5 — Live Sync: optymalizacja Honey i Smart Stock

- **Honey 0.1.1 alpha:** wspólny cykl 9 minut aktywnej rozgrywki, próg poniżej 50% limitu F6 lub docelowego lokalnego zapasu (domyślnie po 100 sztuk miodu i wosku). Natywne zadania i walidacja zbioru pozostają. Pakiet zawiera nowy plik src/DemandCycle.cs. Aktualizacja z 0.1.0 korzysta z istniejącej polityki archiwizacji pojedynczego, kanonicznego DLL, z weryfikacją GUID/assembly/wersji i możliwością przywrócenia po błędzie.
- **Smart Stock 0.1.6 alpha:** lokalne szopy i składy uzupełniane od poniżej 50% do pełna; przy braku pracy odstęp skanów 10 s na strefę, źródła opału wyszukiwane po sprawdzeniu zapotrzebowania. Pakiet zawiera RefillPolicy.cs. Zatwierdzono aktualizację z 0.1.4 i 0.1.5. Natywne dostawy z tartaku bez zmian.

Najpierw w Managerze 0.3.4 kliknij **Aktualizacje Managera** i zainstaluj 0.3.5 (stary kod nie akceptuje nowej polityki aktualizacji Honey). Po restarcie kliknij **Live Sync • GitHub** i zaktualizuj oba mody przy zamkniętej grze i GOG Galaxy. Zachowaj kopię zapisu; przed zamknięciem gry pozwól dostawcom zakończyć rozpoczęte kursy. Konfiguracje i zapis nie są przenoszone przez Managera. Zmiany w źródłach i manifestach nie potwierdzają kompilacji DLL ani poprawnego działania w grze; oba mody pozostają alpha.


## Manager 0.3.6 — własne logo (historia)

Kliknij **Własny PNG**, wybierz przygotowany obraz i potwierdź ustawienie jako domyślnego logo. Manager zachowa oryginalny PNG jako `manager-logo.png` w swoim katalogu. Możesz również samodzielnie umieścić tam plik o tej nazwie. **Przywróć logo** odtwarza zapisany obraz; **SaveIcon.png** nadal wyświetla oryginalny plik gry. Jeśli logo jest nieobecne lub uszkodzone, Manager wraca do dotychczasowego podglądu. GIF i PNG bez potwierdzenia pozostają jednorazowymi podglądami. Plik logo nie jest dołączony do aktualizacji i nie jest nadpisywany przez mechanizm aktualizacji. Nie zmieniono plików gry ani katalogu modów. Testy zapisu i odczytu logo wykonano z prawdziwym Tk; pełne GUI na Windows wymaga sprawdzenia.


## Manager 0.3.7 — wbudowane logo „inteligenty cmentarz” (historia)

Logo jest częścią aktualizacji Managera i działa od razu po restarcie, także offline. Nie trzeba pobierać osobnego PNG ani wybierać pliku. Zasób PNG 720×240 zapisano w module `manager_logo_asset.py`, zgodnym z dotychczasowym mechanizmem aktualizacji i weryfikacją hashów. Usunięto przycisk i odczyt SaveIcon.png z interfejsu; oryginalny plik gry pozostaje nietknięty. Stary moduł `save_icon.py` pozostaje wyłącznie dla zgodności z manifestami wcześniejszych wersji. Własne logo zapisane świadomie przez użytkownika nadal ma pierwszeństwo. Testy modułu logo i prawdziwego dekodera Tk: 8/8 lokalnie, w tym brak pliku gry, uszkodzony własny PNG, zachowanie proporcji i SHA-256 zasobu. Dodano test uruchomienia pełnego okna bez gry; pełny test GUI na Windows nadal do wykonania.


## Manager 0.3.8 — uproszczony panel logo

Usunięto przyciski **Pokaż screeny**, obie strzałki, **Przywróć logo**, **Galeria wydawcy** oraz **Własny PNG**. Prawy panel zawiera nagłówek, logo i podpis, a miejsce po kontrolkach zajmuje podgląd. Usunięto również nieużywaną obsługę pobierania screenów. Wcześniej zapisany własny plik `manager-logo.png` pozostaje bez zmian. Katalog modów, instalacja, raporty i aktualizacje działają według dotychczasowych zasad. Cztery testy wydzielonego panelu z prawdziwymi widgetami Tk i osiem testów modułu logo zaliczono lokalnie na Linux; pełny test okna Managera na Windows pozostaje do wykonania.

## Smart Stock 0.1.7 alpha

Katalog przypina wersję testową z obsługą natywnego transportu marmuru do składu fabryki i progiem 50% → 100%. Aktualizacja z 0.1.6 zachowuje konfigurację i archiwizuje dotychczasowe DLL zgodnie z mechanizmem aktualizacji Smart Stock. Opcje `[SmartStock] MarmurFabryka = true`, `[Optymalizacja] ProgMarmuru = 50`. Testy kontrolera na atrapach natywnego API oraz walidacja katalogu i skrótów IL zakończone poprawnie; rzeczywisty identyfikator składu i kompilacja z bibliotekami użytkownika wymagają testu na kopii zapisu. Brak zweryfikowanego celu pozostawia natywną trasę. Szczegóły: [Smart Stock](https://github.com/sliferek2-cmyk/gk2_smartstock/pull/5).
