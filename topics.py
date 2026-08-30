# -*- coding: utf-8 -*-
"""Feinere Themen-Klassen (Äquivalenzklassen) als Ergänzung zu buzzwords.py.

Während buzzwords.py nur 20 sehr breite Begriffe abdeckt, zerlegt dieses Modul
dieselben Themen in kleinere, spezifischere Klassen (~65), damit das
Ko-Occurrence-Netz eine feinere semantische Struktur zeigt.

Prinzip: jede Klasse = ein Label (Repräsentant) + ein Regex, der alle
äquivalenten Formulierungen erfasst. Angewendet auf den normalisierten Text
(Titel + Beschreibung), Umlaute -> ASCII (siehe buzzwords.norm_text).

Genutzt von: scripts/export/build_topic_cooccurrence.py
"""
import re

from buzzwords import norm_text

TOPICS = {
    # Digital / Tech
    "Künstliche Intelligenz": r"\bki\b|\bai\b|kunstliche intelligenz|artificial intelligence|machine learning|deep learning|chatgpt|sprachmodell|algorithmus|algorithmen|robotik|automatisierung",
    "Digitalisierung": r"digitalisierung|digitale transformation|digitaler wandel|digitaler souveranitat",
    "Daten & Datenschutz": r"\bdaten\b|datenschutz|big data|datensouveranitat",
    "Plattformökonomie": r"plattformokonomie|plattformkapitalismus|plattformarbeit|plattformregulierung|gig.?economy|crowdwork|lieferando|airbnb|uber eats|taskrabbit",
    "Cyber & Überwachung": r"cyber|uberwachung|verschlusselung|hacking|staatstrojaner|vorratsdatenspeicherung",
    "Medien & Journalismus": r"\bmedien\b|journalismus|journalist|pressefreiheit|offentlichkeit|zeitung|rundfunk",
    "Social Media": r"social media|soziale medien|instagram|facebook|tiktok|\btwitter\b|\bxing\b|youtube",

    # Klima / Energie / Umwelt
    "Klimakrise": r"\bklima\b|klimawandel|klimakrise|klimaschutz|klimaneutral|erderwarmung|treibhausgas|\bco2\b|klimapolitik",
    "Energiewende": r"energiewende|erneuerbare|solar|photovoltaik|windkraft|windenergie|stromnetz|\bspeicher\b",
    "Atomenergie": r"atomkraft|atomenergie|kernenergie|nuklear|\bakw\b|kernkraft|atomausstieg",
    "Wasserstoff": r"wasserstoff|hydrogen|power.?to.?x",
    "Umwelt & Natur": r"\bumwelt\b|biodiversitat|naturschutz|artenvielfalt|okologisch|landschaft",
    "Nachhaltigkeit": r"nachhaltigkeit|sustainable|sustainability|kreislaufwirtschaft",
    "Verkehr & Mobilität": r"verkehr|mobilitat|\bbahn\b|offentlicher nahverkehr|elektromobilitat|fahrrad|verkehrswende",

    # Politik / Staat
    "Demokratie & Wahlen": r"demokratie|democracy|demokratisch|wahlrecht|wahlen|\bwahl\b|parlament|burgerrat|volksentscheid",
    "Rechtsextremismus": r"rechtsextrem|rechtsradikal|faschismus|\bafd\b|neonazi|volkisch|extremismus",
    "Populismus & Autokratie": r"populismus|autokrat|autoritar|illiberal|diktatur|totalitar",
    "Links & Kapitalismuskritik": r"sozialismus|antikapital|kapitalismuskritik|\bmarx\b|klassenkampf|linke politik",
    "Verfassung & Rechtsstaat": r"verfassung|rechtsstaat|grundgesetz|grundrecht|gewaltenteilung|bundesverfassungsgericht",
    "Justiz & Strafrecht": r"justiz|strafrecht|\bgericht\b|staatsanwaltschaft|urteil|rechtsprechung",
    "Menschenrechte": r"menschenrechte|human rights|menschenrechtsverletzung|\bamnesty\b",
    "Zivilgesellschaft & Protest": r"zivilgesellschaft|protest|aktivismus|\bengagement\b|burgerbeteiligung|ehrenamt|demonstration|\bstreik\b",
    "Föderalismus & Kommunen": r"foderalismus|kommune|kommunal|\blander\b|bundeslander",

    # Europa / International
    "Europa & EU": r"europa|europe|europaisch|\beu\b|brussel|europawahl|europaische union",
    "China": r"\bchina\b|chinesisch|\bchinese\b|beijing|peking|shanghai",
    "Russland": r"russland|russisch|moskau|\bputin\b|kreml|russische",
    "USA & Transatlantik": r"\busa\b|amerika|transatlantisch|washington|\bbiden\b|\btrump\b",
    "Globaler Süden": r"globaler suden|global south|entwicklungspolitik|entwicklungszusammenarbeit|dekolonial|postkolonial",
    "NATO & Sicherheitspolitik": r"\bnato\b|sicherheitspolitik|verteidigung|bundnis|rustungskontrolle",
    "Frieden & Abrüstung": r"\bfrieden\b|abrustung|atomwaffen|waffenkontrolle|pazifismus|friedenspolitik",

    # Konflikt / Krieg
    "Ukraine-Krieg": r"ukraine|kiew|ukrainisch|russischer angriffskrieg",
    "Nahost": r"nahost|israel|palastina|gaza|\bhamas\b|nahostkonflikt|jerusalem",
    "Militär & Bundeswehr": r"militar|bundeswehr|waffenlieferung|aufrustung|wehrpflicht|zeitenwende",

    # Gesellschaft / Soziales
    "Migration & Flucht": r"migration|flucht|fluchtling|gefluchtet|asyl|integration|zuwanderung|einwanderung|vertreibung",
    "Gender & Feminismus": r"gender|feminism|feminist|gleichstellung|geschlecht|frauenrechte|sexismus",
    "Queer & LGBTQ": r"queer|lgbt|homosexuell|transgender|transgeschlecht|diversitat",
    "Rassismus & Antisemitismus": r"rassismus|antisemitismus|diskriminierung|fremdenfeindlich|antimuslimisch",
    "Armut & Ungleichheit": r"armut|ungleichheit|soziale gerechtigkeit|umverteilung|mindestlohn|reichtum|sozialstaat",
    "Sozialpolitik & Rente": r"\brente\b|rentenpolitik|sozialpolitik|sozialversicherung|grundsicherung|burgergeld",
    "Gesundheit & Pflege": r"gesundheit|pflege|krankenhaus|gesundheitswesen|krankenversicherung|\barzt\b|impfung|pandemie",
    "Psychische Gesundheit": r"psychisch|depression|mentale gesundheit|burn.?out|psychotherapie",
    "Wohnen & Stadt": r"wohnen|wohnungsmarkt|\bmiete\b|mietpreis|stadtentwicklung|wohnungsbau|obdachlos",
    "Familie & Kinder": r"familie|kinder|eltern|kindergeld|vereinbarkeit|familienpolitik",

    # Wirtschaft / Arbeit
    "Wirtschaftspolitik": r"wirtschaft|okonom|wirtschaftspolitik|konjunktur|standortpolitik",
    "Finanzen & Kapitalismus": r"kapitalismus|finanzmarkt|finanzkrise|banken|\baktien\b|borse|schuldenbremse|fiskalpolitik|steuerpolitik",
    "Inflation & Preise": r"inflation|preissteigerung|energiekosten|lebenshaltungskosten|teuerung",
    "Arbeit & Arbeitsmarkt": r"\barbeit|arbeitslosigkeit|beschaftigung|beruf|karriere|fachkrafte|arbeitswelt",
    "Gewerkschaft & Mitbestimmung": r"gewerkschaft|mitbestimmung|tarif|betriebsrat|streik|arbeitskampf",
    "Industrie & Mittelstand": r"industrie|handwerk|produktion|mittelstand|unternehmen",

    # Bildung / Wissenschaft
    "Schule & Bildung": r"\bschule\b|\bbildung\b|bildungspolitik|lehrer|unterricht|schulsystem|kindergarten|\bkita\b",
    "Hochschule & Wissenschaft": r"hochschule|universitat|studium|wissenschaft|akademisch|professor|forschung|promotion|stipendium",
    "Weiterbildung": r"weiterbildung|fortbildung|lebenslanges lernen|qualifizierung",

    # Kultur / Geschichte
    "Kultur & Kunst": r"\bkultur\b|\bkunst\b|kunstler|museum|theater|ausstellung|kulturpolitik",
    "Literatur": r"literatur|roman|\bbuch\b|lesen|\bautor\b|schriftsteller|poesie",
    "Musik": r"musik|konzert|komponist|orchester|\bband\b",
    "Film & Kino": r"\bfilm\b|\bkino\b|dokumentarfilm",
    "Geschichte & Erinnerung": r"geschichte|erinnerung|gedenken|historisch|nationalsozialismus|holocaust|shoah|ns-zeit|erinnerungskultur",
    "DDR & Ostdeutschland": r"\bddr\b|ostdeutschland|wiedervereinigung|mauerfall|ostdeutsche",

    # Recht / Ethik / Religion
    "Ethik & Werte": r"ethik|moral|verantwortung|\bwerte\b|werteordnung|ethisch",
    "Religion & Glaube": r"religion|kirche|glaube|christentum|islam|judentum|theolog|spiritualit|interreligios",
    "Philosophie": r"philosophie|philosophisch|aufklarung|\bdenken\b",

    # Studienwerk-spezifisch
    "Leistung & Meritokratie": r"\bleistung|meritokrat|begabung|exzellenz|\belite\b",
    "Bildungschancen & Aufstieg": r"aufstieg|chancengleichheit|bildungsgerechtigkeit|soziale mobilitat",
}

COMPILED = {label: re.compile(pat) for label, pat in TOPICS.items()}


def match_topics(text):
    """Liste der getroffenen Themen-Labels für einen Text."""
    t = norm_text(text)
    return [label for label, rx in COMPILED.items() if rx.search(t)]
