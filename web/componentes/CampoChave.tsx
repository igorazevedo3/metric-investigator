import type { Textos } from '@/lib/textos'

const CRIAR = 'https://platform.openai.com/api-keys'

type Campo = { textos: Textos; chave: string; mudar: (chave: string) => void }

/** A chave fica só no estado da página: nada de localStorage, cookie ou endereço. */
function Entrada({ textos, chave, mudar }: Campo) {
  const t = textos.chave
  return (
    <label className="campo">
      {t.rotulo}
      <input
        type="password"
        value={chave}
        placeholder={t.exemplo}
        autoComplete="off"
        spellCheck={false}
        data-1p-ignore
        data-lpignore="true"
        aria-describedby="aviso-chave"
        onChange={(evento) => mudar(evento.target.value)}
      />
    </label>
  )
}

/** No formulário, onde a pessoa decide se usa a própria chave. */
export function CampoChave({ aberto, ...campo }: Campo & { aberto: boolean }) {
  const t = campo.textos.chave
  return (
    <details className="propria" open={aberto}>
      <summary>{t.titulo}</summary>
      <div>
        <Entrada {...campo} />
        <ul id="aviso-chave" className="nota">
          <li>{t.guarda}</li>
          <li>{t.custo}</li>
          <li>
            {t.cuidado}{' '}
            <a href={CRIAR} target="_blank" rel="noreferrer">
              {t.criar}
            </a>
          </li>
        </ul>
      </div>
    </details>
  )
}

/** Na revisão, quando a página foi recarregada. A caixa é fixa, então ocupa pouco. */
export function ChaveDeNovo(campo: Campo) {
  return (
    <div className="propria">
      <div>
        <Entrada {...campo} />
        <p id="aviso-chave" className="nota">
          {campo.textos.chave.deNovo}
        </p>
      </div>
    </div>
  )
}
