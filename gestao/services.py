"""Regras de apresentação dos indicadores do painel de licenças."""

from collections import Counter

from .models import Licenca


def resumir_licencas(licencas, hoje, situacao=""):
    """Calcula indicadores antes do filtro por situação.

    Mantém os totais por status visíveis mesmo quando a tabela é
    filtrada por uma situação específica.
    """
    registros = [(licenca, licenca.classificar(hoje)) for licenca in licencas]
    contagem = Counter(status for _, status in registros)
    totais = [(status.label, contagem[status]) for status in Licenca.Situacao]

    if situacao:
        registros = [(licenca, status) for licenca, status in registros if status == situacao]

    return registros, totais
