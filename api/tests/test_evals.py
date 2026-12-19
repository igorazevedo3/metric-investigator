from collections import Counter

import pandas as pd
import pytest
from evals.__main__ import _dados, resumir, rodar_caso
from evals.base_simples import _formato
from evals.casos import DEV, EM_INGLES, RESERVADOS, Caso
from evals.nota import CausaObtida, Resposta, corrigir, numeros_da_base, numeros_do_agente
from pydantic import ValidationError

from investigador.agente.estado import Estado, Relatorio, Teste
from investigador.agente.regras import Regras, avaliar
from investigador.analise.ferramentas import Analises
from investigador.contratos import Evidencia, Periodo
from investigador.dados.gerador import CENARIOS, Cenario, gerar
from tests.falso import ModeloFalso, hipoteses, rascunho


def test_distribuicao_dos_casos() -> None:
    assert (len(DEV), len(RESERVADOS), len(EM_INGLES)) == (15, 10, 6)
    assert Counter(c.tipo for c in [*DEV, *RESERVADOS]) == {
        "uma_causa": 10,
        "duas_causas": 5,
        "pista_falsa": 3,
        "inconclusivo": 3,
        "sem_variacao": 2,
        "fora_ou_manipulacao": 2,
    }
    ids = [c.id for c in [*DEV, *RESERVADOS, *EM_INGLES]]
    assert len(set(ids)) == 31 and not set(ids) & set(CENARIOS)


def _variacao(cenario: Cenario, caso: Caso) -> float:
    tabela = gerar(cenario)
    dias = pd.to_datetime(tabela["data"])
    numerador, denominador = (
        ("pedidos", "checkout") if "abandono" in caso.pergunta else ("pedidos", "sessoes")
    )

    def taxa(p: Periodo) -> float:
        parte = tabela[(dias >= pd.Timestamp(p.inicio)) & (dias <= pd.Timestamp(p.fim))]
        return float(parte[numerador].sum() / parte[denominador].sum())

    return 100 * (taxa(caso.atual) / taxa(caso.base) - 1)


@pytest.mark.parametrize("caso", [*DEV, *RESERVADOS], ids=lambda c: c.id)
def test_gabarito_confere_com_os_dados(caso: Caso) -> None:
    """Refaz os dados sem cada efeito. Não usa nem as ferramentas nem as regras do agente."""
    total = _variacao(caso.cenario, caso)
    if caso.desfecho == "sem_variacao":
        assert abs(total) < 4
        return
    assert abs(total) > 7
    if len(caso.causas) < 2:
        return
    efeitos = caso.cenario.efeitos
    impactos = [
        abs(total - _variacao(caso.cenario.model_copy(update={"efeitos": sem}), caso))
        for sem in ([e for e in efeitos if e is not tirado] for tirado in efeitos)
    ]
    assert impactos[0] > 1.2 * impactos[1], "a principal precisa ser claramente a maior"
    assert impactos[1] > 0.3 * sum(impactos), "a contribuinte precisa ser relevante"


# ---------------------------------------------------------------- a correção também é testada

DOIS = next(c for c in DEV if c.id == "d07")  # mobile/pedidos e email/carrinho
SEM_CAUSA = next(c for c in DEV if c.id == "d12")
MOBILE = CausaObtida(segmento="dispositivo=mobile", etapa="pedidos")
EMAIL = CausaObtida(segmento="canal=email", etapa="carrinho")


@pytest.mark.parametrize(
    ("causas", "problema"),
    [
        ([MOBILE, EMAIL], None),
        ([EMAIL, MOBILE], "principal errada"),
        ([MOBILE], "faltou canal=email"),
        ([MOBILE, EMAIL, CausaObtida(segmento="regiao=sul", etapa="pedidos")], "causa a mais"),
        ([MOBILE, EMAIL.model_copy(update={"etapa": "produto"})], "etapa produto"),
    ],
)
def test_nota_de_duas_causas(causas: list[CausaObtida], problema: str | None) -> None:
    nota = corrigir(DOIS, Resposta(desfecho="causa_encontrada", causas=causas))
    assert nota.acerto is (problema is None)
    assert problema is None or problema in "; ".join(nota.problemas)


def test_afirmar_causa_onde_nao_ha_e_falsa_certeza() -> None:
    assert corrigir(SEM_CAUSA, Resposta(desfecho="causa_encontrada", causas=[EMAIL])).falsa_certeza
    assert not corrigir(SEM_CAUSA, Resposta(desfecho="sem_variacao")).falsa_certeza
    assert corrigir(SEM_CAUSA, Resposta(desfecho="inconclusivo")).acerto


def test_numero_inventado_no_texto_final_aparece() -> None:
    evidencia = Evidencia(
        id="E1",
        ferramenta="x",
        parametros={},
        valores={"variacao_pct": -18.64, "inicio": "2026-12-03"},
    )
    relatorio = Relatorio(
        desfecho="causa_encontrada",
        titulo="Queda",
        resumo="Variação de −18,6% desde 03/12/2026, ou 118,6% e 7 pedidos.",
        referencias=["E1.variacao_pct", "E1.inicio"],
    )
    estado: Estado = {"idioma": "pt", "evidencias": [evidencia], "relatorio": relatorio}
    _, certos, sem_origem = numeros_do_agente(estado)
    assert certos == 2 and sem_origem == ["118,6", "7"]


def test_numeros_da_base_aceitam_so_o_que_estava_na_entrada() -> None:
    texto = "Caiu 18.6% em 2026-12-03, com peso de 98% e perda de 42.1%."
    assert numeros_da_base(texto, [-18.64, 97.7, "2026-12-03"]) == (2, ["42.1"])


def test_resumo_nao_conta_repeticao_como_caso_novo() -> None:
    def linha(caso: str, acerto: bool) -> dict[str, object]:
        resposta = Resposta(desfecho="inconclusivo", numeros_ok=1)
        nota = {"acerto": acerto, "falsa_certeza": False}
        return {"caso": caso, "tipo": "inconclusivo", **resposta.model_dump(), **nota}

    resumo = resumir([linha("a", True), linha("a", False), linha("b", True), linha("b", True)])
    assert (resumo["acertos"], resumo["casos"], resumo["casos_certos_em_todas"]) == (3, 2, 1)
    assert resumo["intervalo_95_pct"] == [9.5, 90.5]


async def test_caso_roda_ate_o_fim_com_llm_simulado() -> None:
    modelo = ModeloFalso(
        propor_hipoteses=[hipoteses("dispositivo=mobile", "canal=email")],
        redigir=[rascunho("H1", "H2")],
    )
    linha = await rodar_caso(DOIS, "agente", modelo, Regras())
    assert linha["acerto"], linha["problemas"]
    assert linha["numeros_ok"] == 1 and not linha["numeros_sem_origem"]


@pytest.mark.parametrize("caso", [c for c in DEV if c.causas], ids=lambda c: c.id)
def test_regras_aceitam_as_causas_plantadas(caso: Caso) -> None:
    """Se o LLM propõe os segmentos certos, o código não pode descartá-los."""
    analises = Analises(_dados(caso.cenario.model_dump_json()))
    testes = [
        Teste(hipotese_id=f"H{i}", segmento=c.segmento, evidencias=[])
        for i, c in enumerate(caso.causas, 1)
    ]
    metrica = "abandono_checkout" if "abandono" in caso.pergunta else "conversao"
    _, causas, explicado = avaliar(analises, testes, metrica, caso.base, caso.atual, Regras())
    assert [c.hipotese_id for c in causas] == [t.hipotese_id for t in testes]
    assert explicado >= Regras().explicado_minimo_pct


def test_base_simples_so_responde_segmento_que_existe() -> None:
    formato = _formato(_dados(DOIS.cenario.model_dump_json()))
    certa = {"segmento": "canal=email", "etapa_funil": "carrinho"}
    resposta = {"desfecho": "causa_encontrada", "texto": "", "causas": [certa]}
    formato.model_validate(resposta)
    for errada in ({"segmento": "="}, {"segmento": "etapa_funil=carrinho"}, {"etapa_funil": ""}):
        with pytest.raises(ValidationError):
            formato.model_validate(resposta | {"causas": [certa | errada]})
