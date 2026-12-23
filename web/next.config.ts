import type { NextConfig } from 'next'

const config: NextConfig = {
  // Comprimir seguraria os eventos da investigação até o fim.
  compress: false,
  async redirects() {
    const portugues = [{ type: 'header' as const, key: 'accept-language', value: 'pt.*' }]
    // A demo já morou em /pt e /en. Um link antigo leva junto a conversa que estava aberta.
    const daDemo = ['caso', 'investigacao', 'mensagem', 'tecnico'].map((key) => ({
      source: '/:idioma(pt|en)',
      has: [{ type: 'query' as const, key }],
      destination: '/:idioma/demo',
      permanent: false,
    }))
    return [
      ...daDemo,
      { source: '/', has: portugues, destination: '/pt', permanent: false },
      { source: '/', destination: '/en', permanent: false },
    ]
  },
  async rewrites() {
    // Na Vercel, quem leva /api para o Python é o vercel.json.
    if (process.env.VERCEL) return []
    const api = process.env.API_URL ?? 'http://127.0.0.1:8123'
    return [{ source: '/api/:caminho*', destination: `${api}/api/:caminho*` }]
  },
}

export default config
