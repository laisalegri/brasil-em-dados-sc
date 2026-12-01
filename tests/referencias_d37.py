"""R01–R15 fixados com os valores da tabela do D37 (teste T27 do revisor de qualidade)."""

from decimal import Decimal

# Valores da tabela do D37 (docs/validacao_dashboards.md), na ordem dos componentes. Classe
# ALERTA no relatório: se o IBGE revisar a série, este teste falha de propósito; confira a revisão
# e atualize a tabela do D37, os documentos e estes valores juntos.
R01_R15_DO_D37 = {
    "R01": [7610361],
    "R02": [6248436],
    "R03": [Decimal("513392972000.00")],
    "R04": [Decimal("153726009000.00")],
    "R05": [6362734, 293, 2],
    "R06": ["Joinville", 616317, Decimal("8.0984"), "Florianópolis", 537211, Decimal("7.0589"),
            "Blumenau", 361261, Decimal("4.7470")],
    "R07": ["Joinville", Decimal("49815877000.00"), Decimal("9.7033"), "Itajaí",
            Decimal("48195909000.00"), Decimal("9.3877"), "Florianópolis",
            Decimal("31190132000.00"), Decimal("6.0753")],
    "R08": [421240, 537211, Decimal("27.53")],
    "R09": [Decimal("6.5444"), Decimal("9.3877")],
    "R10": [293, 70],
    "R11": ["Araquari", Decimal("218625.97")],
    "R12": [Decimal("52591.20"), 295],
    "R13": [61, 51],
    "R14": [295, 0, False],
    "R15": [295, 295, False],
}
