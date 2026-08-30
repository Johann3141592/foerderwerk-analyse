# -*- coding: utf-8 -*-
"""Zentrale Buzzword-Definitionen.

Ein Buzzword ist ein thematischer Begriff (Regex), angewendet auf den
normalisierten Text (Titel + Beschreibung). Umlaute werden zu ASCII, damit die
Muster simpel bleiben.

Genutzt von: enrich.py, export_gephi.py, plot_buzzwords.py
"""
import re

BUZZWORDS = {
    "KI / Künstl. Intelligenz": r"\bki\b|\bai\b|kunstliche intelligenz|artificial intelligence|machine learning|deep learning|chatgpt|algorithmus|algorithmen|automatisierung|robotik",
    "Klima": r"klima|climate|klimawandel|klimaschutz|klimakrise|klimaneutral|co2|treibhausgas|emission|erderwarmung|klimapolitik",
    "Krieg / Konflikt": r"krieg|konflikt|militar|verteidigung|waffen|rustung|aufrustung|nato|sicherheitspolitik|geopolit|frieden",
    "Demokratie": r"demokratie|democracy|demokratisch|wahlen|wahlrecht|parlament|autokrat|populismus|totalitar|zivilgesellschaft",
    "Europa": r"europa|europe|europaisch|european|\beu\b|brussel",
    "Energie": r"energie|energy|energiewende|strom|erneuerbar|wasserstoff|kernenergie|kohleausstieg",
    "Migration / Flucht": r"migration|flucht|fluchtling|gefluchtet|migrant|asyl|integration|zuwanderung|einwanderung|vertreibung|grenze",
    "Gender / Feminismus": r"gender|feminism|feminist|gleichstellung|geschlecht|frauen|diversitat|queer|lgbt",
    "Digitalisierung": r"digitalisierung|digital|datenschutz|digitaler wandel",
    "Nachhaltigkeit / Umwelt": r"nachhaltigkeit|sustainable|sustainability|okologisch|umwelt|biodiversitat|artenvielfalt|naturschutz",
    "Leistung / Meritokratie": r"leistung|meritokrat",
    "Verantwortung / Ethik": r"verantwortung|ethik|moral|ethisch",
    "China": r"\bchina\b|chinesisch|chinese|beijing|peking|shanghai",
    "Wirtschaft": r"wirtschaft|economy|okonom|kapitalismus|inflation|wachstum",
    "Religion / Glaube": r"religion|religios|kirche|theolog|islam|christentum|judentum|spiritualit|muslim|christlich",
    "Bildung / Universität": r"bildung|schule|universitat|hochschule|studium|lehre|paedagog|didaktik",
    "Gesundheit / Medizin": r"gesundheit|medizin|krankheit|pflege|therapie|psychisch|arzt",
    "Kultur / Kunst": r"kultur|kunst|kuenstler|kunstler|literatur|musik|theater|museum",
    "Recht / Justiz": r"justiz|verfassung|strafrecht|menschenrechte|rechtsstaat|grundrecht|\bgericht\b",
    "Arbeit / Arbeitswelt": r"arbeit|arbeitswelt|arbeitsmarkt|beruf|beschaftigung|karriere",
}

COMPILED = {label: re.compile(pat) for label, pat in BUZZWORDS.items()}


def norm_text(s):
    if not isinstance(s, str):
        return ""
    s = s.lower()
    for a, b in [("ä", "a"), ("ö", "o"), ("ü", "u"), ("ß", "ss")]:
        s = s.replace(a, b)
    return s


def match_buzzwords(text):
    """Liste der getroffenen Buzzword-Labels für einen Text."""
    t = norm_text(text)
    return [label for label, rx in COMPILED.items() if rx.search(t)]
