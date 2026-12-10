# -*- coding: utf-8 -*-
"""Terminálová aplikace Examinator.

Otázky se načítají z textových souborů ve složce Testy_zdroj_otazek.
Výsledky jednotlivých testů se ukládají do složky Vysledky_testu.
"""

import os
import random
import re
import unicodedata
from datetime import datetime
from pathlib import Path


# ============================================================
# NASTAVENÍ PROGRAMU
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
QUESTION_DIR = BASE_DIR / "Testy_zdroj_otazek"
RESULT_DIR = BASE_DIR / "Vysledky_testu"

MIN_POCET_OTAZEK = 14
PISMENA_ODPOVEDI = ("A", "B", "C", "D")

# Hranice známek: od kolika procent se uděluje daná známka.
# Známka 1: 90–100 %, 2: 75–89,99 %, atd.
HRANICE_ZNAMEK = (
    (90, 1),
    (75, 2),
    (60, 3),
    (45, 4),
    (0, 5),
)

STUPNICE_TEXT = "<100-90>,(90-75>,(75-60>,(60-45>,(45-0>"


# ============================================================
# POMOCNÉ FUNKCE
# ============================================================

def clear_screen():
    """Vyčistí terminál podle používaného operačního systému."""
    os.system("cls" if os.name == "nt" else "clear")


def cekat_na_enter():
    input("\nPokračujte stisknutím Enter...")


def odstranit_diakritiku(text):
    """Převede text na ASCII bez české diakritiky."""
    normalizovany = unicodedata.normalize("NFKD", text)
    return "".join(
        znak for znak in normalizovany
        if not unicodedata.combining(znak)
    )


def vytvorit_cast_nazvu(text):
    """Upraví jméno pro bezpečné použití v názvu souboru."""
    text = odstranit_diakritiku(text.strip().lower())
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_") or "nezadano"


def nacist_otazky(slozka):
    """Načte a zkontroluje otázky ze všech TXT souborů ve složce.

    Vrací seznam slovníků. Každý slovník obsahuje otázku, odpovědi,
    autora a název zdrojového souboru.
    """
    vsechny_otazky = []

    if not slozka.exists() or not slozka.is_dir():
        print(f"Chyba: Složka {slozka} neexistuje.")
        return vsechny_otazky

    # Windows může skrývat přípony souborů. Proto přijímáme .txt
    # bez ohledu na velikost písmen a také soubory bez přípony.
    # Ostatní soubory (např. README.md) ignorujeme.
    soubory = sorted(
        cesta for cesta in slozka.iterdir()
        if cesta.is_file() and (cesta.suffix.lower() == ".txt" or not cesta.suffix)
    )
    if not soubory:
        nalezene = [cesta.name for cesta in slozka.iterdir() if cesta.is_file()]
        print(f"Chyba: Ve složce {slozka} nebyly nalezeny zdrojové TXT soubory.")
        if nalezene:
            print("Soubory, které program ve složce vidí:")
            for nazev in nalezene:
                print(f"  - {nazev}")
        else:
            print("Složka je prázdná.")
        print("Zkontrolujte, že jsou soubory přímo v této složce a mají příponu .txt.")
        return vsechny_otazky

    for cesta_souboru in soubory:
        try:
            with cesta_souboru.open("r", encoding="utf-8-sig") as soubor:
                radky = soubor.readlines()
        except (OSError, UnicodeError) as chyba:
            print(f"Varování: Soubor {cesta_souboru.name} nelze přečíst: {chyba}")
            continue

        if not radky:
            print(f"Varování: Soubor {cesta_souboru.name} je prázdný.")
            continue

        prvni_radek = radky[0].strip()
        if not prvni_radek.startswith("Autor:"):
            print(
                f"Varování: Soubor {cesta_souboru.name} nemá "
                "na prvním řádku autora. Soubor se přeskočí."
            )
            continue

        autor = prvni_radek[len("Autor:"):].strip()
        if not autor:
            print(f"Varování: V souboru {cesta_souboru.name} chybí jméno autora.")
            continue

        aktualni_otazka = None
        pocet_otazek_souboru = 0

        def ulozit_aktualni_otazku():
            """Zkontroluje a případně uloží právě načítanou otázku."""
            nonlocal aktualni_otazka, pocet_otazek_souboru

            if aktualni_otazka is None:
                return

            odpovedi = aktualni_otazka["odpovedi"]
            pocet_spravnych = sum(1 for _, spravna in odpovedi if spravna)

            if len(odpovedi) != 4:
                print(
                    f"Varování: Otázka v souboru {cesta_souboru.name} "
                    f"má {len(odpovedi)} odpovědí místo 4. Přeskakuje se."
                )
            elif pocet_spravnych != 1:
                print(
                    f"Varování: Otázka v souboru {cesta_souboru.name} "
                    "nemá právě jednu správnou odpověď. Přeskakuje se."
                )
            else:
                vsechny_otazky.append({
                    "otazka": aktualni_otazka["otazka"],
                    "odpovedi": odpovedi.copy(),
                    "autor": autor,
                    "soubor": cesta_souboru.name,
                })
                pocet_otazek_souboru += 1

            aktualni_otazka = None

        for cislo_radku, puvodni_radek in enumerate(radky[1:], start=2):
            radek = puvodni_radek.strip()

            # Prázdné řádky včetně řádků obsahujících pouze mezery ignorujeme.
            if not radek:
                continue

            if radek.startswith("Otázka:"):
                ulozit_aktualni_otazku()
                text_otazky = radek[len("Otázka:"):].strip()
                # Ve zdrojových souborech může být po dvojtečce pomocné „x“.
                # Odstraníme ho, aby se nezobrazovalo v zadání otázky.
                if text_otazky.startswith("x"):
                    text_otazky = text_otazky[1:].lstrip()

                if not text_otazky:
                    print(
                        f"Varování: Prázdné zadání otázky v souboru "
                        f"{cesta_souboru.name}, řádek {cislo_radku}."
                    )
                    # Vytvoříme neplatnou otázku, která bude při kontrole přeskočena.
                    aktualni_otazka = {"otazka": "", "odpovedi": []}
                else:
                    aktualni_otazka = {
                        "otazka": text_otazky,
                        "odpovedi": [],
                    }

            elif radek.startswith(("0;", "1;")):
                if aktualni_otazka is None:
                    print(
                        f"Varování: Odpověď bez předchozí otázky v souboru "
                        f"{cesta_souboru.name}, řádek {cislo_radku}."
                    )
                    continue

                text_odpovedi = radek[2:].strip()
                if not text_odpovedi:
                    print(
                        f"Varování: Prázdná odpověď v souboru "
                        f"{cesta_souboru.name}, řádek {cislo_radku}."
                    )

                aktualni_otazka["odpovedi"].append(
                    (text_odpovedi, radek.startswith("1;"))
                )

            else:
                print(
                    f"Varování: Neznámý řádek v souboru {cesta_souboru.name}, "
                    f"řádek {cislo_radku}. Příslušná otázka může být přeskočena."
                )
                if aktualni_otazka is not None:
                    # Neplatný řádek zneplatní počet odpovědí otázky.
                    aktualni_otazka["odpovedi"].append((radek, False))

        ulozit_aktualni_otazku()

        print(
            f"Načteno {pocet_otazek_souboru} platných otázek "
            f"ze souboru {cesta_souboru.name}."
        )

    return vsechny_otazky


def ziskat_text(jmeno, prijmeni):
    """Načte jméno a příjmení, prázdný vstup opakuje."""
    while not jmeno:
        jmeno = input("Jméno: ").strip()
        if not jmeno:
            print("Jméno nesmí být prázdné.")

    while not prijmeni:
        prijmeni = input("Příjmení: ").strip()
        if not prijmeni:
            print("Příjmení nesmí být prázdné.")

    return jmeno, prijmeni


def zadat_pocet_otazek(maximum):
    """Vyžádá kladný celý počet otázek, který nepřesahuje maximum."""
    while True:
        vstup = input(f"Počet otázek (1–{maximum}): ").strip()
        try:
            pocet = int(vstup)
        except ValueError:
            print("Zadejte celé číslo.")
            continue

        if 1 <= pocet <= maximum:
            return pocet

        print(f"Počet musí být v rozsahu 1 až {maximum}.")


def ziskat_odpoved():
    """Načte odpověď A–D, nezávisle na velikosti písmen."""
    while True:
        odpoved = input("Zadej svou odpověď (A, B, C, D): ").strip().upper()
        if odpoved in PISMENA_ODPOVEDI:
            return odpoved
        print("Neplatná volba. Zadejte A, B, C nebo D.")


def urcit_znamku(procenta):
    """Určí známku podle konstant HRANICE_ZNAMEK."""
    for hranice, znamka in HRANICE_ZNAMEK:
        if procenta >= hranice:
            return znamka
    return 5


def zobrazit_otazku(student, poradi, celkem, otazka):
    """Zamíchá odpovědi a zobrazí jednu otázku."""
    odpovedi = otazka["odpovedi"].copy()
    random.shuffle(odpovedi)

    clear_screen()
    print("=" * 60)
    print(f"Student: {student}")
    print(f"Otázka {poradi} / {celkem}")
    print(f"Autor: {otazka['autor']}")
    print(f"Soubor: {otazka['soubor']}")
    print("=" * 60)
    print(f"\nOtázka: {otazka['otazka']}\n")

    for index, (text_odpovedi, je_spravne) in enumerate(odpovedi):
        print(f"{PISMENA_ODPOVEDI[index]}) {text_odpovedi}")

    spravne_pismeno = next(
        PISMENA_ODPOVEDI[index]
        for index, (_, je_spravne) in enumerate(odpovedi)
        if je_spravne
    )

    return odpovedi, spravne_pismeno



# ============================================================
# TEST A VYHODNOCENÍ
# ============================================================

def vyhodnotit_vysledek(pocet_spravnych, pocet_otazek):
    """Vypočítá chyby, procenta a známku."""
    pocet_spatnych = pocet_otazek - pocet_spravnych
    procenta = pocet_spravnych / pocet_otazek * 100
    znamka = urcit_znamku(procenta)

    return pocet_spatnych, procenta, znamka


def ulozit_vysledek(
    jmeno,
    prijmeni,
    pocet_otazek,
    pocet_spravnych,
    pocet_spatnych,
    procenta,
    znamka,
    chybne_odpovedi,
    datum_cas,
):
    """Uloží výsledek testu do samostatného TXT souboru."""
    RESULT_DIR.mkdir(parents=True, exist_ok=True)

    jmeno_soubor = (
        f"{vytvorit_cast_nazvu(prijmeni)}_"
        f"{vytvorit_cast_nazvu(jmeno)}_"
        f"{datum_cas.strftime('%Y%m%d_%H%M%S')}_"
        f"{pocet_otazek}_{znamka}.txt"
    )
    cesta_vysledku = RESULT_DIR / jmeno_soubor

    radky = [
        f"Vypracoval/a: {jmeno} {prijmeni}",
        f"Otázek v testu: {pocet_otazek}",
        f"Správně zodpovězeno: {pocet_spravnych}",
        f"Špatně zodpovězeno: {pocet_spatnych}",
        f"Výsledná známka: {znamka}",
        f"Procentní úspěšnost: {procenta:.2f} %",
        f"Stupnice: {STUPNICE_TEXT}",
        f"Datum a čas vyhodnocení: {datum_cas.strftime('%-d.%-m.%Y, %H:%M:%S') if os.name != 'nt' else datum_cas.strftime('%d.%m.%Y, %H:%M:%S')}",
        "",
        "----------------------",
        "Chybně zodpovězeno:",
        "",
    ]

    for zaznam in chybne_odpovedi:
        radky.append(f"Otázka: {zaznam['otazka']}")
        # Ukládáme všechny odpovědi přesně v pořadí, v jakém se zobrazily.
        radky.extend(zaznam["odpovedi"])
        radky.append("")

    radky.append("----------------------")

    try:
        cesta_vysledku.write_text("\n".join(radky) + "\n", encoding="utf-8")
    except OSError as chyba:
        print(f"\nChyba při ukládání výsledku: {chyba}")
        return None

    return cesta_vysledku


def spustit_test(jmeno, prijmeni, vsechny_otazky):
    """Provede jeden test a zobrazí i uloží jeho výsledek."""
    student = f"{jmeno} {prijmeni}"
    pocet_otazek = zadat_pocet_otazek(len(vsechny_otazky))

    vybrane_otazky = random.sample(vsechny_otazky, pocet_otazek)
    pocet_spravnych = 0
    chybne_odpovedi = []

    for poradi, otazka in enumerate(vybrane_otazky, start=1):
        zobrazene_odpovedi, spravne_pismeno = zobrazit_otazku(
            student, poradi, pocet_otazek, otazka
        )

        zadana_odpoved = ziskat_odpoved()
        if zadana_odpoved == spravne_pismeno:
            pocet_spravnych += 1
            print("\nSprávně!")
        else:
            print(f"\nChybně. Správná odpověď byla {spravne_pismeno}.")

            chybne_odpovedi.append({
                "otazka": otazka["otazka"],
                "odpovedi": [
                    text_odpovedi
                    for text_odpovedi, _ in zobrazene_odpovedi
                ],
            })

        if poradi < pocet_otazek:
            cekat_na_enter()

    pocet_spatnych, procenta, znamka = vyhodnotit_vysledek(
        pocet_spravnych, pocet_otazek
    )
    datum_cas = datetime.now()

    clear_screen()
    print("=" * 60)
    print("VÝSLEDEK TESTU")
    print("=" * 60)
    print(f"Student: {student}")
    print(f"Počet otázek: {pocet_otazek}")
    print(f"Správné odpovědi: {pocet_spravnych}")
    print(f"Chybné odpovědi: {pocet_spatnych}")
    print(f"Úspěšnost: {procenta:.2f} %")
    print(f"Výsledná známka: {znamka}")
    print("=" * 60)

    cesta = ulozit_vysledek(
        jmeno,
        prijmeni,
        pocet_otazek,
        pocet_spravnych,
        pocet_spatnych,
        procenta,
        znamka,
        chybne_odpovedi,
        datum_cas,
    )

    if cesta:
        print(f"\nVýsledek byl uložen do:\n{cesta}")

    cekat_na_enter()


# ============================================================
# HLAVNÍ MENU
# ============================================================

def nabidka_pokracovani():
    """Vrátí volbu dalšího postupu."""
    while True:
        print("\nCo chcete udělat dál?")
        print("1 – Nový test se stejným studentem")
        print("2 – Nový test s jiným studentem")
        print("3 – Ukončit aplikaci")

        volba = input("Vaše volba: ").strip()
        if volba in ("1", "2", "3"):
            return volba
        print("Neplatná volba. Zadejte 1, 2 nebo 3.")


def main():
    clear_screen()
    print("=" * 60)
    print("                    EXAMINATOR")
    print("=" * 60)
    print(f"Načítám otázky ze složky: {QUESTION_DIR}\n")

    vsechny_otazky = nacist_otazky(QUESTION_DIR)

    pocet_zdroju = len({
        otazka["soubor"] for otazka in vsechny_otazky
    })

    if len(vsechny_otazky) < MIN_POCET_OTAZEK:
        print(
            f"\nTest nelze spustit. Je potřeba alespoň "
            f"{MIN_POCET_OTAZEK} platných otázek, načteno: "
            f"{len(vsechny_otazky)}."
        )
        cekat_na_enter()
        return

    if pocet_zdroju < 2:
        print(
            "\nTest nelze spustit. Platné otázky musí být rozděleny "
            "alespoň do dvou souborů."
        )
        cekat_na_enter()
        return

    print(
        f"\nCelkem načteno {len(vsechny_otazky)} platných otázek "
        f"z {pocet_zdroju} souborů."
    )

    jmeno, prijmeni = ziskat_text("", "")

    while True:
        spustit_test(jmeno, prijmeni, vsechny_otazky)
        volba = nabidka_pokracovani()

        if volba == "3":
            print("\nDěkujeme za použití aplikace Examinator.")
            break
        if volba == "2":
            jmeno, prijmeni = ziskat_text("", "")


if __name__ == "__main__":
    main()
