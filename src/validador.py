"""
Validador de legendas e textos.

Suplementos e produtos naturais NÃO podem ser anunciados como remédio.
As regras da ANVISA (ex.: RDC 243/2018 e RDC 727/2022) proíbem prometer cura,
tratamento ou prevenção de doenças. Este arquivo barra os termos mais comuns.
Isto NÃO substitui a orientação de um profissional de regulamentação.
"""
import re

TERMOS_PROIBIDOS = [
    r"\bcura\b", r"\bcurar\b", r"\bcura[mn]\b", r"\btrata(r|mento)?\b",
    r"\bprev[eê]n[a-z]*\b", r"\bprevenir\b", r"\bremédio\b", r"\bremedio\b",
    r"\bmedicamento\b", r"\bmilagr[a-z]*\b", r"\bemagrec[a-z]*\b",
    r"\bqueima[r]? gordura\b", r"\bdiabetes\b", r"\bcâncer\b", r"\bcancer\b",
    r"\bhipertens[aã]o\b", r"\bdepress[aã]o\b", r"\bansiedade\b",
    r"\bcolesterol\b", r"\bgarantid[oa]\b", r"\bresultado garantido\b",
    r"\b100% eficaz\b", r"\bsubstitui\b", r"\bantes e depois\b",
    r"\bdispensa (o )?m[eé]dico\b", r"\bcovid\b",
]

AVISO_PADRAO = (
    "Suplementos alimentares não são medicamentos e não substituem uma "
    "alimentação equilibrada. Consulte um profissional de saúde."
)


def verificar(texto: str) -> list[str]:
    """Devolve a lista de termos problemáticos encontrados (vazia = ok)."""
    achados = []
    for padrao in TERMOS_PROIBIDOS:
        m = re.search(padrao, texto, flags=re.IGNORECASE)
        if m:
            achados.append(m.group(0))
    return achados


def validar_post(post: dict) -> list[str]:
    """Junta todos os textos do post e procura termos proibidos."""
    partes = [post.get("legenda", ""), post.get("titulo", "")]
    partes += [s.get("titulo", "") + " " + s.get("texto", "") for s in post.get("slides", [])]
    return verificar(" ".join(partes))
