# Przykład: aplikacja do paragonów dla biur rachunkowych

Produkt, firmy i osoby w tym przykładzie są zmyślone. To wycinek: pokazuje sposób pisania. Pełny dokument ma 35-45 postaci, a szybki 12-18.

## Co podał użytkownik

> Apka Paragonik. Klient biura robi zdjęcie paragonu, a apka wysyła dane do księgowej. 99 zł miesięcznie za biuro. Biura to pokochają, bo nie ma nic takiego na rynku. Czy warto z tym wystartować?

## Co Claude proponuje, zanim zacznie pisać

**Rozumiem to tak:** Paragonik zbiera zdjęcia paragonów od klientów biur rachunkowych, a płaci biuro.

| Grupa | Ile kont | Czego chce | Dlaczego może odmówić |
|---|---|---|---|
| Właściciele małych biur | 9 | mniej przepisywania | obawa, że klienci nie zainstalują aplikacji |
| Biura z dużym programem księgowym | 6 | jednego systemu | mają już moduł do skanowania |
| Klienci biur (**nie było ich w opisie**) | 8 | świętego spokoju | to oni mają robić zdjęcia, a nic z tego nie mają |
| Pracownice biur (**nie było ich w opisie**) | 4 | mniej poprawek | sprawdzanie błędów może trwać dłużej niż przepisanie |
| Producenci programów, media, grupy, izby | 11 | | |
| Kwitek Software i jego założyciel | 2 | | |

**Czego nie brałbym za pewnik:**
- „Biura to pokochają”: korzyść ma biuro, ale pracę wykonuje klient biura.
- „Nie ma nic takiego”: programy księgowe miewają skanowanie, a dziś konkurencją jest też koperta i WhatsApp.

**Pytania:** 1) Co ma rozstrzygnąć symulacja? Proponuję: czy zacząć od biur bez modułu do skanowania. 2) Czy rozmawiałeś już z jakimś biurem? Zakładam, że nie.

Napisz „ok”, a zrobię według tego, albo powiedz, co zmienić.

## Dokument do wgrania

```markdown
# Paragonik: nowa aplikacja do zbierania paragonów dla biur rachunkowych

W marcu 2027 roku Kwitek Software z Poznania planuje sprzedaż Paragonika małym biurom rachunkowym w Polsce. Biura rachunkowe dostają dziś paragony i faktury od klientów w kopertach, mailem i przez WhatsApp, zwykle tuż przed terminem rozliczenia VAT.

## Produkt

Paragonik, aplikacja od Kwitek Software, odczytuje datę, kwotę i NIP ze zdjęcia paragonu i przekazuje je do biura rachunkowego. Paragonik kosztuje 99 zł miesięcznie za całe biuro, bez limitu klientów. Paragonik nie księguje dokumentów i nie zastępuje programu księgowego.

Tomasz Wilk jest założycielem Kwitek Software. Tomasz Wilk wierzy, że biura rachunkowe pokochają Paragonika, ale nie ma na to dowodów. Tomasz Wilk przyznaje, że Paragonik myli się przy wyblakłych paragonach i że księgowa musi sprawdzić odczytane dane.

## Możliwi kupujący

Osoby w tej części są zmyślone i pokazują typowe sytuacje.

Barbara Olszak prowadzi biuro rachunkowe Saldo w Radomiu i zatrudnia dwie osoby. Barbara Olszak dostaje paragony w kopertach i przepisuje je wieczorami. Barbara Olszak chętnie skróciłaby tę pracę, ale boi się, że starsi klienci nie zainstalują aplikacji. Barbarę Olszak przekonałoby, gdyby pięciu jej klientów używało Paragonika przez miesiąc bez pomocy.

Rafał Duda jest właścicielem biura rachunkowego Duda i Wspólnicy we Wrocławiu z 200 klientami. Rafał Duda płaci już za FakturPlus z modułem do skanowania. Rafał Duda nie chce drugiej aplikacji i kolejnego hasła. Rafał Duda zmieniłby zdanie tylko wtedy, gdyby Paragonik wysyłał dane wprost do FakturPlus.

## Osoby wpływające na zakup

Marcin Bąk prowadzi warsztat samochodowy w Radomiu i jest klientem Barbary Olszak z biura Saldo. Marcin Bąk wozi paragony w schowku auta i oddaje je raz w miesiącu. Marcin Bąk uważa, że fotografowanie paragonów to praca, za którą płaci biuru Saldo. Marcin Bąk robiłby zdjęcia, gdyby biuro Saldo obniżyło mu opłatę.

## Konkurenci i dzisiejsze rozwiązania

FakturPlus to program księgowy używany między innymi przez biuro Duda i Wspólnicy. FakturPlus ma płatny moduł do skanowania dokumentów. Handlowcy FakturPlus mówią klientom, że jeden program jest bezpieczniejszy niż kilka małych aplikacji.

## Media, eksperci i instytucje

Ewa Rutka prowadzi grupę internetową Księgowe po Godzinach. Ewa Rutka testuje programy dla biur rachunkowych i opisuje ich błędy. Ewa Rutka po awarii innej aplikacji radzi członkiniom, aby pytały o kopie danych i miejsce ich przechowywania. Barbara Olszak czyta wpisy Ewy Rutki przed każdym zakupem.

## Relacje i spory

Barbara Olszak i Rafał Duda znają się z grupy Księgowe po Godzinach i nie zgadzają się co do małych aplikacji. Rafał Duda radzi Barbarze Olszak kupić FakturPlus, a Barbara Olszak odpowiada, że FakturPlus jest dla niej za drogi. Tomasz Wilk z Kwitek Software poprosił Ewę Rutkę o test Paragonika.
```

## Polecenie symulacji

```text
W marcu 2027 Kwitek Software ogłasza w grupach dla księgowych start Paragonika za 99 zł miesięcznie za biuro. Zbadaj, jak przez dwa tygodnie reagują właściciele małych biur rachunkowych w Polsce, ich klienci, konkurenci i osoby opiniotwórcze. Opisz, jakie obiekcje się pojawiają i kto je zgłasza, które argumenty zmieniają zdanie rozmówców, kto na kogo wpływa i co pozostaje niejasne. Pokaż także osoby obojętne. Nie podawaj prognoz sprzedaży ani odsetka kupujących.
```

## Uwagi w czacie, nie w dokumencie

- **Założenia:** klienci biur mają smartfony; biuro płaci, a nie jego klient; konkurent ma moduł do skanowania.
- **Źródła:** opis produktu i cena od użytkownika. Danych rynkowych nie sprawdzano.
- **Najważniejsze założenie:** że klient biura zechce robić zdjęcia. Zapytaj o to najpierw prawdziwe biura i ich klientów.
