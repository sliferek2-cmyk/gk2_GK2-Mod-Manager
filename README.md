# GK2 Mod Manager v0.1.0

Niezależne, bezpieczne narzędzie diagnostyczne do Graveyard Keeper 2 na Windows. Nie jest modem BepInEx i nie zmienia plików gry. Nie wymaga instalowania dodatków do Pythona ani uprawnień administratora. Analiza działa offline; połączenie z internetem jest potrzebne tylko wtedy, gdy trzeba doinstalować Pythona. Nie pobiera i nie wykonuje obcych bibliotek DLL.

## Uruchomienie

1. Zamknij grę (zalecane dla spójnego odczytu plików).
2. Pobierz [ZIP](https://github.com/sliferek2-cmyk/gk2_GK2-Mod-Manager/archive/refs/heads/main.zip) i wypakuj cały folder do `mody` w katalogu gry.
3. Uruchom `Sprawdz-mody.cmd`. Skrypt sprawdzi, czy działa stabilny Python 3.8 lub nowszy. Jeżeli nie, zaproponuje instalację oficjalnego Pythona 3.14.11, a następnie uruchomi raport. Nie musisz samodzielnie szukać instalatora. Narzędzie samo znajdzie folder gry po katalogach nadrzędnych; można też przeciągnąć folder gry na CMD.
4. Raport tekstowy i JSON znajdziesz w podfolderze `raporty`. Nie nadpisujemy poprzednich raportów. Prześlij najnowszy raport do analizy po aktualizacji.

```text
Graveyard Keeper 2/
├── GraveyardKeeper2.exe
├── GraveyardKeeper2_Data/
├── BepInEx/
└── mody/
    └── gk2_GK2-Mod-Manager-main/
        ├── Sprawdz-mody.cmd
        ├── Zainstaluj-Pythona.cmd
        ├── Zainstaluj-Pythona.ps1
        ├── manager.py
        ├── climeta.py
        ├── catalog.json
        ├── reference.json
        └── raporty/
```

## Python — automatyczne przygotowanie środowiska

- Jeśli Python 3.8+ w stabilnym wydaniu już działa, niczego nie pobieramy ani nie instalujemy. Skrypt testuje interpreter i potrzebne moduły biblioteki standardowej; pomija pusty alias Microsoft Store.
- Jeśli go brakuje, skrypt prosi o zgodę, dobiera architekturę (x64, ARM64 albo x86) i pobiera przypiętą wersję **3.14.11** wyłącznie z `https://www.python.org/ftp/python/3.14.11/`. To oficjalne stabilne wydanie z 8.12.2026. SHA-256 sprawdzamy według [oficjalnej strony wydania](https://www.python.org/downloads/release/python-31411/), a podpis Authenticode musi być poprawny i pochodzić od Python Software Foundation.
- Po poprawnej weryfikacji uruchamiamy oficjalny instalator dla bieżącego użytkownika (`%LOCALAPPDATA%\Programs\Python\Python314`). Dodaje on interpreter do PATH użytkownika, nie do systemowego PATH. Nie usuwamy starych wersji, nie zmieniamy skojarzeń plików i nie instalujemy dodatkowych pakietów z internetu. Do pobrania służy systemowy Windows PowerShell, bez trwałych zmian jego polityki uruchamiania. W razie błędu pobierania, podpisu, sumy kontrolnej lub instalacji raport nie ruszy na niezweryfikowanym interpreterze.
- Po instalacji sprawdzamy nowy interpreter pod dokładną ścieżką i od razu wykonujemy raport — nie trzeba ponownie uruchamiać CMD, chyba że sam instalator wymaga restartu systemu.
- Możesz także uruchomić `Zainstaluj-Pythona.cmd`, aby przygotować Pythona bez wykonywania raportu. Działa według tych samych zasad i nie instaluje drugiej kopii, jeśli kompatybilny interpreter jest już dostępny.

Pierwsze pobranie wymaga połączenia z internetem. ZIP zawiera skrypty instalacyjne, a nie instalator EXE; przy każdej instalacji pobieramy oficjalny plik z ustaloną sumą kontrolną. Po przygotowaniu Pythona skanowanie działa całkowicie offline. Nie pobieramy wersji beta ani losowych instalatorów. Przypiętą wersję i skróty należy aktualizować po sprawdzeniu kolejnego wydania bezpieczeństwa Pythona.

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
6. Dopiero po analizie zdecyduj, czy dostosować mod do nowego SHA, wyłączyć go, czy zachować. Menedżer nie usuwa, nie wyłącza i nie instaluje modów automatycznie. Jedyną opcjonalną instalacją jest sam Python, po zgodzie użytkownika.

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
