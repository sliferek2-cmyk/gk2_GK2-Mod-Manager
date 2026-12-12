# Gildia Zombiaków — F7, 0.1.5 alpha

Samodzielny plugin BepInEx dla Graveyard Keeper 2, build 1.013.6.4038afd58a, z GK2 Fixes (QuickSave v2 + Water Fix). SHA-256 Assembly-CSharp.dll: `7f8170ceee77ca3750aae1532a989f696742ecccb16491090dffb3f52099dfa4`.

## Instalacja i obsługa

- Wykonaj kopię gry i zapisów. Zamknij grę i GOG Galaxy. BepInEx 5/HarmonyX musi być już obecny.
- Zainstaluj przez katalog GK2 Mod Manager (po włączeniu pakietu do gałęzi używanej przez menedżer) lub pobierz pliki tego pakietu: `Install.ps1`, `Zbuduj-i-zainstaluj.cmd`, `src/ZombieGuild.cs`. Zachowaj strukturę katalogów, uruchom CMD i wskaż grę. Instalator kompiluje lokalnie, bez pobierania zależności; odmawia nadpisania istniejącego DLL.
- Wczytaj grę jednoosobową, F7 otwiera/zamyka Gildię Zombiaków. F5/F6/F8 nie są zmieniane. Klawisz i Enabled można zmienić w `BepInEx/config/pl.gk2.zombieguild.cfg`.
- Pierwsza kolumna: imię nadane przy wskrzeszeniu (jeśli odczytane), niżej rola i ID. Brak odczytu nie jest zastępowany wymyślonym imieniem; szczegóły pokazują źródło pola.
- Lista jest odświeżana co 2 s tylko w otwartym oknie. Bezczynne są na górze; można wyświetlić tylko je. Szczegóły pokazują ID, natywny stan i podstawę klasyfikacji. Położenie: strefa, scena i współrzędne X/Z, przydział osobno.
- Deinstalacja: przy zamkniętej grze usuń wyłącznie `BepInEx/plugins/GK2.ZombieGuild/GK2.ZombieGuild.dll`.

## Zakres i ograniczenia

Źródło: natywny rejestr `ZombieSystemData.zombieOnSceneWgoIds` oraz `GetZombie(SGuid)`, używany także przez Smart Porters. Wszystkie wpisy rejestru, nie tylko bieżąca scena gracza; deduplikacja po SGuid.Id. Pomijane są obiekty tymczasowe. Zombie w przedmiotach/poza tym rejestrem nie są liczone. Nie zakładamy, że rejestr obejmuje wszystkie niezaładowane sceny; to trzeba sprawdzić w grze.

Imię: próba odczytu jawnie nazwanych pól imienia i dedykowanych danych zombie. Dokładne pole imienia przy wskrzeszeniu nie zostało potwierdzone w rzeczywistym DLL; test na dwóch zombie o różnych własnych imionach jest konieczny. Brak nazwy to „Imię nieustalone”, a log wskazuje nazwy dostępnych członków i źródło odczytu, bez logowania samych imion. Po instalacji 0.1.0 lub 0.1.1 przez wcześniejszy ZIP aktualizacja z Managera archiwizuje stary kanoniczny DLL.

Poziom: od 0.1.4 wyłącznie liczba czerwonych czaszek, bez odczytu ogólnych pól Level. Dokładne pole **nie zostało jeszcze potwierdzone** w DLL; kreska oznacza brak danych, nie zero. Szczegóły pokazują źródło liczby, a log zapisuje schemat związanych z czaszkami pól, właściwości i metod.

Status: ruch, zlecenie dostawcy, jednoznaczne natywne stany lub flagi. Dla dostawcy brak zlecenia i ruchu traktowany jest jako bezczynność; to heurystyka. Zatrzymanie lub brak ruchu innego typu nie wystarcza do uznania za bezczynnego. Nierozpoznane stany są oznaczone jako „Brak odczytu stanu”; nie należy interpretować ich jako bezczynności. Nie obiecujemy pełnej klasyfikacji wszystkich typów zombie bez testów na właściwym buildzie.

Mod nie ma patchy Harmony, nie zapisuje stanu gry, nie przydziela zadań, nie przesuwa zombie. Wyłącznie odczyt danych na głównym wątku. Wersja alpha, bez kompilacji z rzeczywistymi bibliotekami i bez testu w grze. Nie wspiera co-op. Log pierwszego zombie każdego typu pokazuje dostępne nazwy pól i właściwości do dopracowania poziomów i stanów.

## Testy akceptacyjne (na kopii zapisu)

1. Zainstaluj; sprawdź Install.log i BepInEx/LogOutput.log. Brak błędów kompilacji, plugin zgłasza F7.
2. F7 otwiera/zamyka okno; F5, F6, F8 działają jak wcześniej. Panel jest nieaktywny w co-op.
3. Porównaj liczbę i strefy zombie z faktyczną obsadą, także po przejściu między scenami. Sprawdź zombie przenoszone, magazynowane i tymczasowe.
4. Porównaj własne imiona nadane przy wskrzeszeniu (również polskie znaki i dwa identyczne imiona różnych zombie), także po ponownym wczytaniu. Porównaj liczbę czerwonych czaszek z UI gry, także dla zombiaków z białymi czaszkami. Sprawdź filtr liczby, sortowanie w obydwu kierunkach, prawdziwe zero i brak danych. Jeżeli jest kreska lub niezgodność, prześlij log z wpisami ZombieGuild diagnostic i zrzut poziomu w grze.
5. Sprawdź dostawcę w ruchu, z zadaniem, oczekującego bez zlecenia, zablokowanego; tragarza, ogrodnika, rybaka i produkcję. Statusy „Brak odczytu stanu” nie powinny trafić do filtra bezczynnych.
6. Zmień zadanie, przejdź do innej mapy, wyjdź do menu i wczytaj inny zapis; lista powinna się odświeżyć i nie zachowywać poprzednich danych.
7. Zweryfikuj, że po usunięciu DLL zapis działa jak przed instalacją.

W razie problemu prześlij Install.log oraz BepInEx/LogOutput.log, najlepiej z krótkim opisem i ekranem F7.

## Poprawka instalatora (0.1.1)

Plik odpowiedzi kompilatora `compile.rsp` i `Install.log` są zapisywane w UTF-8. Usuwa to zgłoszony błąd CS2007 (`/nostdlib+-`) spowodowany kodowaniem UTF-7. Kod i wersja samego pluginu nie zmieniły się. W Managerze 0.3.0 wybierz Live Sync, a potem ponów instalację z nowego przypiętego commitu. Nie uruchamiaj starego katalogu roboczego z nieudanej instalacji.

## 0.1.2 — poprawki kompilacji

Na podstawie logu Windows (instalator UTF-8 już działa): usunięto oba błędy CS0104 przez jawne System.Object.ReferenceEquals i ostrzeżenie CS0108 przez zmianę nazwy pola enabled na guildEnabled. Klucz konfiguracji General.Enabled, GUID, obsługa F7, odczyt imion, logika i wygląd bez zmian. Zatwierdzona aktualizacja z 0.1.0 i 0.1.1 przez Managera. Ponowna kompilacja i test w grze konieczne.

## 0.1.3 — stylizowany panel

Rzeczywiste, interaktywne okno F7 ma nieprzezroczyste ciemne tło, złote obramowania, ilustracje ról i lokalizacji wycięte z zaakceptowanej makiety, kolorowe statusy, skalowanie do ekranu i przewijanie. Portrety są ilustracjami ról, nie portretami konkretnych postaci. Odczyt rejestru niezmieniony. Klucze zombie_name_* są przekazywane do LLBase.L, tego samego mechanizmu lokalizacji co City Shop Markers; w razie braku tłumaczenia imię jest nieustalone, klucz pozostaje w szczegółach. Poziomy i nierozpoznane stany nadal wymagają logu z gry. Kompilacja i wygląd 0.1.3 nie zostały potwierdzone na rzeczywistym Windows/Unity. W razie problemu prześlij Install.log i BepInEx/LogOutput.log. Aktualizacja 0.1.0–0.1.2 z Managera zachowuje poprzedni DLL.

## 0.1.4 — statusy, wyszukiwanie, sortowanie i czerwone czaszki

- „Brak operacji” zastępuje status bezczynnego. „Brak odczytu stanu” zastępuje „Nieustalony”; nie oznacza bezczynności. Szczegóły pokazują natywny stan, odczyt flag ruchu, pracy, zlecenia i bezczynności dla nieznanego stanu. Dodatkowo rozpoznawane są jawne flagi aktywnego zlecenia danej roli, o ile istnieją. Log zapisuje maksymalnie 120 różnych rozpoznanych kombinacji roli i stanu.
- Pole szukania imienia filtruje zlokalizowaną nazwę, a przy braku odczytu także jej techniczny klucz. Nie rozróżnia wielkości liter. Pole czerwonych czaszek filtruje dokładną liczbę; puste pole nie filtruje. Naciśnięcie nagłówka imienia przełącza A–Z/Z–A, nagłówka czaszek rosnąco/malejąco. Brakujące dane zawsze na końcu sortowania. Domyślne sortowanie zachowuje bezczynne na górze. Filtry można łączyć.
- Poziom jest wyłącznie liczbą czerwonych czaszek. Odczyt dotyczy jawnie nazwanych pól/właściwości instancji zombie lub jego własnych danych ciała/czaszek; brak odczytu lub konflikt źródeł to —, a prawdziwe zero to 0. Nie liczymy białych czaszek, wartości netto, wydajności, jakości, poziomu ogólnego ani limitu obroży. Nie wywołujemy metod gry do obliczania czaszek. Dokładne pole czerwonych czaszek nie zostało potwierdzone w rzeczywistym DLL; wpisy `ZombieGuild red-skull schema` i `ZombieGuild diagnostic` w BepInEx/LogOutput.log pomogą ustalić właściwe pole. W szczegółach podawane jest źródło liczby.
- Aktualizacja zachowuje dotychczasowe UI, grafiki, rejestr, konfigurację i zapis. Aktualizacja z 0.1.0–0.1.3 z Managera. Kompilacja i zgodność odczytu z UI gry wymagają testu na Windows.

## 0.1.5 — rozpoznawanie pracy na stanowisku produkcyjnym

Na podstawie zgłoszenia rzemieślnika przy kamieniu młyńskim dodano odczyt natywnego CraftComponent. Wyszukiwanie komponentu po jego typie na stanowisku i zombiaku; przypisanie receptury do konkretnego zombiaka zgodnie z mechanizmem Global Stock Manager (ParamsData.WorkerForParams lub CraftableAttachedWorker, ewentualnie Worker). Rozpoczęta i niezakończona receptura oznacza „Pracuje”, jeśli nie wykryto wstrzymania, opóźnienia zakończenia lub sprzecznych flag. Nieuruchomiona receptura to „Ma zadanie”, natywna blokada IsPreFinishHeld/IsWorkPausedByMove to „Wstrzymany”. Odczyt nie dowodzi postępu w każdej klatce; zewnętrzne blokady produkcji niewidoczne w tych flagach mogą wymagać osobnej diagnostyki. Sam przydział do stanowiska nie jest dowodem pracy. Brak danych nie jest oznaczany jako bezczynność. Log `ZombieGuild craft schema` / `ZombieGuild craft activity` i szczegóły F7 pokazują źródło rozpoznania. Odczyt metod/flag bez wywoływania operacji start/finish lub modyfikacji gry. Bez zmian grafiki, wyszukiwania, sortowania i odczytu czerwonych czaszek. Aktualizacja z 0.1.0–0.1.4. Kompilację i zachowanie na stanowisku trzeba potwierdzić na właściwej grze.
