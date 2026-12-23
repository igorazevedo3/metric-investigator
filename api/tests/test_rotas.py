"""As proteções da demo, pela API e com LLM simulado. TESTAR_POSTGRES=1 repete tudo no Postgres."""

import asyncio
import json
import logging
import os
import re
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from langsmith import utils as langsmith_utils
from psycopg import sql

from investigador.agente.modelo import Modelo
from investigador.app import criar_app
from investigador.armazenamento import conectar_postgres
from investigador.config import Config
from investigador.identidade import COOKIE
from investigador.limites import Limites, Recusa, abrir_registro
from investigador.preparar import preparar
from tests.falso import INTERPRETACAO, ModeloFalso, hipoteses, rascunho

IP = "203.0.113.7"
PEDIDO = {"cenario": "checkout-mobile", "pergunta": "Por que a conversão caiu?"}
FORA = INTERPRETACAO.model_copy(update={"dentro_do_escopo": False, "motivo": "Outro assunto."})


def modelo_feliz() -> ModeloFalso:
    return ModeloFalso(
        propor_hipoteses=[hipoteses("dispositivo=mobile", "canal=email")],
        redigir=[rascunho("H1")],
    )


@pytest.fixture
def config(tmp_path: Path) -> Iterator[Config]:
    base = Config(
        database_url=None,
        sqlite_path=tmp_path / "estado.sqlite",
        limites_ativos=True,
        segredo="s" * 32,
        na_vercel=True,
    )
    if not os.getenv("TESTAR_POSTGRES"):
        yield base
        return
    # Schema próprio e descartável: os testes não tocam nas tabelas da demo.
    nome = f"mi_teste_{uuid4().hex[:8]}"
    postgres = replace(base, database_url=os.environ["DATABASE_URL"], schema=nome)
    asyncio.run(preparar(postgres))
    yield postgres

    async def remover() -> None:
        async with conectar_postgres(postgres) as conexao:
            await conexao.execute(sql.SQL("drop schema {} cascade").format(sql.Identifier(nome)))

    asyncio.run(remover())


class Demo:
    def __init__(self, config: Config, modelo: ModeloFalso, limites: Limites | None) -> None:
        self.modelo = modelo
        self.chaves: list[str | None] = []  # None é a chave da demo
        self.app = criar_app(config, self._criar_modelo, limites)

    def _criar_modelo(self, chave: str | None) -> Modelo:
        self.chaves.append(chave)
        return self.modelo

    def pessoa(self, ip: str = IP) -> TestClient:
        return TestClient(
            self.app,
            base_url="https://demo.test",
            headers={"x-forwarded-for": ip},
            raise_server_exceptions=False,
        )


Abrir = Callable[..., Demo]


@pytest.fixture
def abrir(config: Config) -> Abrir:
    def criar(modelo: ModeloFalso | None = None, limites: Limites | None = None) -> Demo:
        return Demo(config, modelo or modelo_feliz(), limites)

    return criar


def eventos(corpo: str) -> list[tuple[str, dict[str, Any]]]:
    blocos = [b.split("\n") for b in corpo.strip().split("\n\n")]
    return [(b[0].removeprefix("event: "), json.loads(b[1].removeprefix("data: "))) for b in blocos]


def iniciar(pessoa: TestClient, **extra: Any) -> tuple[str, list[tuple[str, dict[str, Any]]]]:
    resposta = pessoa.post("/api/investigacoes", json=PEDIDO | extra)
    assert resposta.status_code == 200, resposta.text
    lista = eventos(resposta.text)
    return lista[0][1]["id"], lista


def aprovar(pessoa: TestClient, ident: str) -> Any:
    propostas = pessoa.get(f"/api/investigacoes/{ident}").json()["hipoteses"]
    mantidas = [{"id": h["id"], "descricao": h["descricao"]} for h in propostas]
    corpo = {"acao": "aprovar", "hipoteses": mantidas}
    return pessoa.post(f"/api/investigacoes/{ident}/decisao", json=corpo)


def codigo(resposta: Any) -> tuple[int, str]:
    return resposta.status_code, resposta.json()["detail"]["codigo"]


# ---------------------------------------------------------------- fluxo


def test_fluxo_completo_com_pausa_e_retomada(abrir: Abrir) -> None:
    pessoa = abrir().pessoa()
    ident, inicio = iniciar(pessoa)
    assert inicio[-1] == ("etapa", {"nome": "aguardar_aprovacao"})
    assert {"hipoteses", "evidencia", "custo"} <= {tipo for tipo, _ in inicio}

    tela = pessoa.get(f"/api/investigacoes/{ident}").json()
    assert (tela["situacao"], tela["pergunta"]) == ("aguardando", PEDIDO["pergunta"])
    assert len(tela["hipoteses"]) == 2 and tela["relatorio"] is None

    fim = eventos(aprovar(pessoa, ident).text)
    assert fim[-1][0] == "relatorio" and fim[-1][1]["desfecho"] == "causa_encontrada"
    tela = pessoa.get(f"/api/investigacoes/{ident}").json()
    assert tela["situacao"] == "concluida" and tela["relatorio"] == fim[-1][1]
    citadas = {r.split(".")[0] for r in tela["relatorio"]["referencias"]}
    assert citadas and citadas <= {e["id"] for e in tela["evidencias"]}


def test_lista_de_cenarios(abrir: Abrir) -> None:
    corpo = abrir().pessoa().get("/api/cenarios").json()
    assert [c["id"] for c in corpo["cenarios"]] == ["checkout-mobile", "duas-causas", "queda-geral"]
    assert corpo["ao_vivo"] and set(corpo["cenarios"][0]["perguntas"]) == {"pt", "en"}


@pytest.mark.parametrize(
    "ruim",
    [{"pergunta": "oi"}, {"pergunta": "x" * 301}, {"pergunta": "     "}, {"idioma": "fr"}],
)
def test_pedido_invalido_nao_gasta(abrir: Abrir, ruim: dict[str, str]) -> None:
    demo = abrir()
    assert demo.pessoa().post("/api/investigacoes", json=PEDIDO | ruim).status_code == 422
    assert not demo.modelo.recebido
    iniciar(demo.pessoa())


@pytest.mark.parametrize("nome", ["../cenarios/checkout-mobile", "nao-existe", "."])
def test_cenario_so_da_lista(abrir: Abrir, nome: str) -> None:
    resposta = abrir().pessoa().post("/api/investigacoes", json=PEDIDO | {"cenario": nome})
    assert codigo(resposta) == (404, "cenario_desconhecido")


# ---------------------------------------------------------------- uma execução por pessoa


def test_segunda_execucao_e_recusada_com_motivo(abrir: Abrir) -> None:
    pessoa = abrir().pessoa()
    iniciar(pessoa)
    resposta = pessoa.post("/api/investigacoes", json=PEDIDO)
    assert codigo(resposta) == (429, "ja_usou")
    mensagem = resposta.json()["detail"]["mensagem"]
    assert "já usou" in mensagem["pt"] and "already used" in mensagem["en"]


def test_apagar_o_cookie_ou_trocar_de_rede_nao_basta(abrir: Abrir) -> None:
    demo = abrir()
    pessoa = demo.pessoa()
    iniciar(pessoa)
    assert codigo(demo.pessoa().post("/api/investigacoes", json=PEDIDO))[1] == "ja_usou"
    outra_rede = pessoa.post(
        "/api/investigacoes", json=PEDIDO, headers={"x-forwarded-for": "198.51.100.1"}
    )
    assert codigo(outra_rede)[1] == "ja_usou"
    iniciar(demo.pessoa("198.51.100.2"))  # outra pessoa continua podendo


def test_ipv6_da_mesma_casa_conta_como_um(abrir: Abrir) -> None:
    demo = abrir()
    iniciar(demo.pessoa("2001:db8:1:2::1"))
    vizinho = demo.pessoa("2001:db8:1:2:ffff::9").post("/api/investigacoes", json=PEDIDO)
    assert codigo(vizinho)[1] == "ja_usou"
    iniciar(demo.pessoa("2001:db8:1:3::1"))


def test_requisicoes_simultaneas_consomem_uma_execucao(abrir: Abrir) -> None:
    demo = abrir()
    with ThreadPoolExecutor(4) as fila:
        respostas = list(
            fila.map(
                lambda _: demo.pessoa().post("/api/investigacoes", json=PEDIDO).status_code,
                range(4),
            )
        )
    assert sorted(respostas) == [200, 429, 429, 429]
    assert len(demo.modelo.recebido["interpretar"]) == 1


def test_fora_do_escopo_devolve_a_execucao_ate_tres_vezes(abrir: Abrir) -> None:
    demo = abrir(ModeloFalso(interpretar=[FORA]))
    pessoa = demo.pessoa()
    for _ in range(3):
        _, lista = iniciar(pessoa)
        assert lista[-1][1]["desfecho"] == "fora_do_escopo"
    resposta = pessoa.post("/api/investigacoes", json=PEDIDO)
    assert codigo(resposta) == (429, "muitas_tentativas")
    assert len(demo.modelo.recebido["interpretar"]) == 3


def test_reformular_depois_de_recusa_funciona(abrir: Abrir) -> None:
    modelo = modelo_feliz()
    modelo.roteiro["interpretar"] = [FORA, INTERPRETACAO]
    pessoa = abrir(modelo).pessoa()
    iniciar(pessoa)
    _, lista = iniciar(pessoa)
    assert lista[-1] == ("etapa", {"nome": "aguardar_aprovacao"})


def test_falha_nossa_devolve_a_execucao_e_nao_vaza_detalhe(abrir: Abrir) -> None:
    modelo = modelo_feliz()
    modelo.roteiro["propor_hipoteses"] = [
        RuntimeError("chave sk-segredo"),
        hipoteses("canal=email"),
    ]
    pessoa = abrir(modelo).pessoa()
    resposta = pessoa.post("/api/investigacoes", json=PEDIDO)
    assert "sk-segredo" not in resposta.text and "RuntimeError" not in resposta.text
    assert eventos(resposta.text)[-1][1]["desfecho"] == "erro"
    iniciar(pessoa)


# ---------------------------------------------------------------- teto do dia


def test_teto_diario_bloqueia_antes_do_llm(abrir: Abrir) -> None:
    demo = abrir(limites=Limites(por_dia=2))
    iniciar(demo.pessoa("198.51.100.1"))
    iniciar(demo.pessoa("198.51.100.2"))
    antes = len(demo.modelo.recebido["interpretar"])
    resposta = demo.pessoa("198.51.100.3").post("/api/investigacoes", json=PEDIDO)
    assert codigo(resposta) == (429, "teto_diario")
    assert len(demo.modelo.recebido["interpretar"]) == antes


def test_perguntas_recusadas_tambem_tem_teto(abrir: Abrir) -> None:
    demo = abrir(ModeloFalso(interpretar=[FORA]), Limites(chamadas_por_dia=2))
    iniciar(demo.pessoa("198.51.100.1"))
    iniciar(demo.pessoa("198.51.100.2"))
    resposta = demo.pessoa("198.51.100.3").post("/api/investigacoes", json=PEDIDO)
    assert codigo(resposta)[1] == "teto_diario"


# ---------------------------------------------------------------- só quem criou


def test_sem_o_cookie_de_quem_criou_responde_404(abrir: Abrir) -> None:
    demo = abrir()
    dona = demo.pessoa()
    ident, _ = iniciar(dona)
    cookie = dona.cookies[COOKIE]
    estranha = demo.pessoa("198.51.100.1")
    iniciar(estranha)  # tem cookie válido, mas de outra investigação
    forjada = demo.pessoa()
    forjada.cookies.set(COOKIE, cookie[:-1] + ("0" if cookie[-1] != "0" else "1"))
    for pessoa in (demo.pessoa(), estranha, forjada):
        assert codigo(pessoa.get(f"/api/investigacoes/{ident}")) == (404, "nao_encontrada")
        decisao = pessoa.post(f"/api/investigacoes/{ident}/decisao", json={"acao": "cancelar"})
        assert codigo(decisao) == (404, "nao_encontrada")
    assert dona.get(f"/api/investigacoes/{ident}").json()["situacao"] == "aguardando"


def test_cookie_protegido_no_navegador(abrir: Abrir) -> None:
    resposta = abrir().pessoa().post("/api/investigacoes", json=PEDIDO)
    atributos = resposta.headers["set-cookie"].lower()
    assert all(a in atributos for a in ("httponly", "secure", "samesite=lax"))


# ---------------------------------------------------------------- uma decisão só


def test_aprovar_duas_vezes_nao_executa_duas_vezes(abrir: Abrir) -> None:
    demo = abrir()
    pessoa = demo.pessoa()
    ident, _ = iniciar(pessoa)
    with ThreadPoolExecutor(3) as fila:
        respostas = [r.status_code for r in fila.map(lambda _: aprovar(pessoa, ident), range(3))]
    assert sorted(respostas) == [200, 409, 409]
    assert codigo(aprovar(pessoa, ident)) == (409, "ja_decidida")
    assert len(demo.modelo.recebido["redigir"]) == 1


def test_aprovar_sem_hipoteses_nao_perde_a_execucao(abrir: Abrir) -> None:
    pessoa = abrir().pessoa()
    ident, _ = iniciar(pessoa)
    vazia = pessoa.post(f"/api/investigacoes/{ident}/decisao", json={"acao": "aprovar"})
    assert codigo(vazia) == (422, "sem_hipoteses")
    assert aprovar(pessoa, ident).status_code == 200


def test_decidir_o_que_nao_esta_esperando(abrir: Abrir) -> None:
    pessoa = abrir(ModeloFalso(interpretar=[FORA])).pessoa()
    ident, _ = iniciar(pessoa)
    resposta = pessoa.post(f"/api/investigacoes/{ident}/decisao", json={"acao": "cancelar"})
    assert codigo(resposta) == (409, "nao_aguarda_decisao")


# ---------------------------------------------------------------- dados guardados


async def _linhas(config: Config) -> list[dict[str, Any]]:
    async with abrir_registro(config) as registro:
        return await registro.banco.executar("select * from investigacoes")


def test_nenhum_ip_puro_e_gravado(abrir: Abrir, config: Config) -> None:
    pessoa = abrir().pessoa()
    ident, _ = iniciar(pessoa)
    aprovar(pessoa, ident)
    linhas = asyncio.run(_linhas(config))
    assert len(linhas) == 1 and len(linhas[0]["ip_hash"]) == 64
    assert IP not in str(linhas) and PEDIDO["pergunta"] not in str(linhas)
    if not config.database_url:  # o arquivo inteiro, com o estado do LangGraph junto
        gravado = b"".join(p.read_bytes() for p in config.sqlite_path.parent.iterdir())
        assert b"checkout-mobile" in gravado and IP.encode() not in gravado


def test_depois_de_24_horas_o_conteudo_some_e_a_pessoa_pode_de_novo(
    abrir: Abrir, config: Config
) -> None:
    demo = abrir()
    pessoa = demo.pessoa()
    ident, _ = iniciar(pessoa)

    async def envelhecer() -> None:
        async with abrir_registro(config) as registro:
            await registro.banco.executar("update investigacoes set criada_em = criada_em - 86401")

    async def restos() -> int:
        async with abrir_registro(config) as registro:
            linhas = await registro.banco.executar(
                "select count(*) as n from checkpoints where thread_id = ?", [ident]
            )
        return int(linhas[0]["n"])

    asyncio.run(envelhecer())
    assert pessoa.get(f"/api/investigacoes/{ident}").status_code == 404
    assert asyncio.run(restos()) > 0
    novo, _ = iniciar(pessoa)
    assert asyncio.run(restos()) == 0
    assert [x["id"] for x in asyncio.run(_linhas(config))] == [novo]


def test_ver_as_hipoteses_gasta_a_execucao_de_vez(abrir: Abrir, config: Config) -> None:
    """Uma reserva vence em minutos. Depois das hipóteses, só as 24 horas liberam outra."""
    pessoa = abrir().pessoa()
    iniciar(pessoa)

    async def passar_uma_hora() -> None:
        async with abrir_registro(config) as registro:
            await registro.banco.executar("update investigacoes set criada_em = criada_em - 3600")

    asyncio.run(passar_uma_hora())
    assert codigo(pessoa.post("/api/investigacoes", json=PEDIDO)) == (429, "ja_usou")


async def test_reserva_abandonada_vence_sozinha(config: Config) -> None:
    relogio = [1_000_000.0]
    async with abrir_registro(config, agora=lambda: relogio[0]) as registro:
        await registro.reservar("ana", "ip", "c", limitar=True)
        with pytest.raises(Recusa):
            await registro.reservar("ana", "ip", "c", limitar=True)
        relogio[0] += 601
        await registro.reservar("ana", "ip", "c", limitar=True)


def test_a_manutencao_apaga_so_o_que_venceu(abrir: Abrir, config: Config) -> None:
    demo = abrir()
    antiga, _ = iniciar(demo.pessoa("198.51.100.1"))

    async def envelhecer() -> None:
        async with abrir_registro(config) as registro:
            await registro.banco.executar("update investigacoes set criada_em = criada_em - 86401")

    asyncio.run(envelhecer())

    # Gravada direto: iniciar outra já limparia a antiga, e o teste não provaria nada.
    async def reservar() -> str:
        async with abrir_registro(config) as registro:
            return await registro.reservar("outra", "rede", "checkout-mobile", limitar=True)

    recente = asyncio.run(reservar())
    assert {x["id"] for x in asyncio.run(_linhas(config))} == {antiga, recente}
    resposta = demo.pessoa().get("/api/manutencao")
    assert (resposta.status_code, resposta.json()) == (200, {"status": "ok"})
    assert [x["id"] for x in asyncio.run(_linhas(config))] == [recente]


def test_agendamentos_da_vercel_apontam_para_a_manutencao(abrir: Abrir) -> None:
    raiz = Path(__file__).parents[2]
    crons = json.loads((raiz / "vercel.json").read_text("utf-8"))["crons"]
    # O Supabase pede algumas consultas por dia para não pausar o projeto gratuito.
    assert len({c["schedule"] for c in crons}) >= 3
    for cron in crons:
        assert abrir().pessoa().get(cron["path"]).status_code == 200
        # No plano gratuito, mais de uma vez por dia no mesmo agendamento derruba o deploy.
        assert re.fullmatch(r"\d+ \d+ \* \* \*", cron["schedule"])


# ---------------------------------------------------------------- chave do visitante

CHAVE = "sk-proj-VISITANTE" + "a1B2_-" * 5
COM_CHAVE = {"x-openai-key": CHAVE}


def iniciar_com_chave(pessoa: TestClient) -> str:
    resposta = pessoa.post("/api/investigacoes", json=PEDIDO, headers=COM_CHAVE)
    assert resposta.status_code == 200, resposta.text
    return str(eventos(resposta.text)[0][1]["id"])


def test_com_a_propria_chave_nao_gasta_a_cota_nem_o_teto(abrir: Abrir) -> None:
    demo = abrir(limites=Limites(por_dia=1, chamadas_por_dia=1))
    pessoa = demo.pessoa()
    iniciar_com_chave(pessoa)
    iniciar_com_chave(pessoa)
    iniciar(pessoa)  # a cota grátis continua inteira
    assert codigo(pessoa.post("/api/investigacoes", json=PEDIDO))[1] == "ja_usou"
    outra = demo.pessoa("198.51.100.1")
    assert codigo(outra.post("/api/investigacoes", json=PEDIDO))[1] == "teto_diario"
    iniciar_com_chave(pessoa)  # e, sem ela, a chave própria continua servindo
    assert demo.chaves == [CHAVE, CHAVE, None, CHAVE]


def test_chave_propria_tem_teto_para_proteger_o_banco(abrir: Abrir) -> None:
    demo = abrir(limites=Limites(proprias_por_pessoa=1, proprias_por_dia=2))
    iniciar_com_chave(demo.pessoa())
    de_novo = demo.pessoa().post("/api/investigacoes", json=PEDIDO, headers=COM_CHAVE)
    assert codigo(de_novo) == (429, "muitas_proprias")
    iniciar_com_chave(demo.pessoa("198.51.100.1"))
    terceira = demo.pessoa("198.51.100.2")
    assert codigo(terceira.post("/api/investigacoes", json=PEDIDO, headers=COM_CHAVE)) == (
        429,
        "muitas_proprias",
    )


@pytest.mark.parametrize("ruim", ["minha-chave", "sk-curta", CHAVE + " x", "sk-" + "a" * 400])
def test_chave_fora_do_formato_nao_gasta_nem_volta_na_resposta(abrir: Abrir, ruim: str) -> None:
    demo = abrir()
    resposta = demo.pessoa().post("/api/investigacoes", json=PEDIDO, headers={"x-openai-key": ruim})
    assert codigo(resposta) == (422, "chave_invalida") and ruim not in resposta.text
    assert not demo.chaves


def test_quem_comeca_com_a_propria_chave_nunca_termina_com_a_da_demo(abrir: Abrir) -> None:
    demo = abrir()
    pessoa = demo.pessoa()
    ident = iniciar_com_chave(pessoa)
    assert pessoa.get(f"/api/investigacoes/{ident}").json()["chave_propria"] is True
    assert codigo(aprovar(pessoa, ident)) == (422, "precisa_da_chave")
    assert demo.chaves == [CHAVE]
    pessoa.headers.update(COM_CHAVE)  # a recusa não perdeu a investigação
    assert eventos(aprovar(pessoa, ident).text)[-1][0] == "relatorio"
    assert demo.chaves == [CHAVE, CHAVE]


def test_quem_comeca_de_graca_termina_de_graca(abrir: Abrir) -> None:
    demo = abrir()
    pessoa = demo.pessoa()
    ident, _ = iniciar(pessoa)
    assert pessoa.get(f"/api/investigacoes/{ident}").json()["chave_propria"] is False
    pessoa.headers.update(COM_CHAVE)
    aprovar(pessoa, ident)
    assert demo.chaves == [None, None]


def test_cancelar_nao_pede_a_chave_nem_usa_a_da_demo(abrir: Abrir) -> None:
    demo = abrir()
    pessoa = demo.pessoa()
    ident = iniciar_com_chave(pessoa)
    fim = pessoa.post(f"/api/investigacoes/{ident}/decisao", json={"acao": "cancelar"})
    assert eventos(fim.text)[-1][1]["desfecho"] == "cancelada"
    assert demo.chaves == [CHAVE]


def test_sem_a_chave_da_demo_a_do_visitante_funciona(config: Config) -> None:
    pessoa = Demo(replace(config, ao_vivo=False), modelo_feliz(), None).pessoa()
    assert codigo(pessoa.post("/api/investigacoes", json=PEDIDO))[1] == "ao_vivo_indisponivel"
    ident = iniciar_com_chave(pessoa)
    pessoa.headers.update(COM_CHAVE)
    assert eventos(aprovar(pessoa, ident).text)[-1][0] == "relatorio"


class Rede:
    """Faz o papel da OpenAI, que sempre recusa, e do LangSmith. Guarda tudo o que chega."""

    def __init__(self, status: int) -> None:
        self.openai: list[str] = []
        self.langsmith: list[bytes] = []
        rede = self

        class Tratador(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self._responder(200, {})

            def do_POST(self) -> None:
                corpo = self.rfile.read(int(self.headers.get("content-length") or 0))
                if not self.path.startswith("/v1/"):
                    rede.langsmith.append(str(self.headers).encode() + corpo)
                    return self._responder(202, {})
                chave = self.headers["authorization"].removeprefix("Bearer ")
                rede.openai.append(chave)
                # A OpenAI devolve um pedaço da chave na mensagem. O pior caso é ela inteira.
                erro = {"message": f"Incorrect API key provided: {chave}", "code": "x"}
                self._responder(status, {"error": erro})

            def _responder(self, codigo: int, corpo: dict[str, Any]) -> None:
                dados = json.dumps(corpo).encode()
                self.send_response(codigo)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(dados)))
                self.send_header("x-should-retry", "false")
                self.end_headers()
                self.wfile.write(dados)

            def log_message(self, format: str, *args: Any) -> None:
                pass

        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), Tratador)
        self.url = f"http://127.0.0.1:{self.servidor.server_port}"
        Thread(target=self.servidor.serve_forever, daemon=True).start()


@pytest.fixture
def rede(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Iterator[Rede]:
    rede = Rede(request.param)
    for nome, valor in {
        "OPENAI_API_KEY": "sk-da-demo",
        "OPENAI_BASE_URL": f"{rede.url}/v1",
        "LANGSMITH_TRACING": "true",
        "LANGSMITH_API_KEY": "ls-falsa",
        "LANGSMITH_ENDPOINT": rede.url,
    }.items():
        monkeypatch.setenv(nome, valor)
    monkeypatch.delenv("MODELO", raising=False)
    langsmith_utils.get_env_var.cache_clear()  # type: ignore[attr-defined]
    yield rede
    rede.servidor.shutdown()
    langsmith_utils.get_env_var.cache_clear()  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    ("rede", "esperado"),
    [
        (401, "chave_recusada"),
        (403, "chave_sem_acesso"),
        (404, "chave_sem_acesso"),
        (429, "chave_sem_credito"),
    ],
    indirect=["rede"],
)
def test_a_chave_so_chega_a_openai(
    rede: Rede, esperado: str, config: Config, caplog: pytest.LogCaptureFixture
) -> None:
    """Com o cliente real: a chave não fica no log, no banco, na resposta nem no LangSmith."""
    caplog.set_level(logging.DEBUG)
    pessoa = TestClient(criar_app(config), base_url="https://demo.test")
    resposta = pessoa.post("/api/investigacoes", json=PEDIDO, headers=COM_CHAVE)
    assert eventos(resposta.text)[-1] == (
        "erro",
        {"codigo": esperado, "mensagem": eventos(resposta.text)[-1][1]["mensagem"]},
    )
    assert set(rede.openai) == {CHAVE}

    registros = "\n".join(
        r.getMessage() + (logging.Formatter().formatException(r.exc_info) if r.exc_info else "")
        for r in caplog.records
    )
    assert "FalhaComChaveDoVisitante" in registros  # a falha foi registrada, sem a chave
    guardado = str(asyncio.run(_linhas(config)))
    if not config.database_url:
        arquivos = [p.read_bytes() for p in config.sqlite_path.parent.iterdir()]
        guardado += b"".join(arquivos).decode("latin-1")
        assert "checkout-mobile" in guardado
    for lugar in (resposta.text, str(resposta.headers), registros, guardado):
        assert "VISITANTE" not in lugar
    assert rede.langsmith == []


@pytest.mark.parametrize("rede", [401], indirect=True)
def test_a_execucao_gratis_continua_no_langsmith(rede: Rede, config: Config) -> None:
    """Prova que o teste acima enxerga o rastro quando ele existe."""
    pessoa = TestClient(criar_app(config), base_url="https://demo.test")
    pessoa.post("/api/investigacoes", json=PEDIDO)
    assert set(rede.openai) == {"sk-da-demo"} and rede.langsmith


# ---------------------------------------------------------------- configuração


def test_no_clone_nao_ha_limite_e_o_cabecalho_nao_engana(config: Config) -> None:
    local = replace(config, limites_ativos=False, segredo=None, na_vercel=False)
    pessoa = Demo(local, modelo_feliz(), None).pessoa()
    iniciar(pessoa)
    iniciar(pessoa)
    com_limite = replace(config, na_vercel=False)
    demo = Demo(com_limite, modelo_feliz(), None)
    iniciar(demo.pessoa("198.51.100.1"))
    inventado = demo.pessoa("198.51.100.2").post("/api/investigacoes", json=PEDIDO)
    assert codigo(inventado)[1] == "ja_usou"


def test_publicado_sem_segredo_recusa_em_vez_de_liberar(
    config: Config, monkeypatch: pytest.MonkeyPatch
) -> None:
    for nome in ("LIMITES_DEMO", "SEGREDO_DEMO", "OPENAI_API_KEY", "MODELO"):
        monkeypatch.delenv(nome, raising=False)
    monkeypatch.setenv("VERCEL", "1")
    ambiente = Config.do_ambiente()
    assert ambiente.limites_ativos and not ambiente.ao_vivo

    modelo = modelo_feliz()
    resposta = (
        Demo(replace(config, segredo=None), modelo, None)
        .pessoa()
        .post("/api/investigacoes", json=PEDIDO)
    )
    assert codigo(resposta) == (500, "falha") and "SEGREDO" not in resposta.text
    sem_chave = Demo(replace(config, ao_vivo=False), modelo, None).pessoa()
    assert codigo(sem_chave.post("/api/investigacoes", json=PEDIDO))[1] == "ao_vivo_indisponivel"
    assert sem_chave.get("/api/cenarios").json()["ao_vivo"] is False
    assert not modelo.recebido
