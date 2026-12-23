import Image from 'next/image'
import type { ReactNode } from 'react'
import { MARCA } from '@/lib/marca'
import type { Idioma } from '@/lib/tipos'

/** O mesmo topo na apresentação e na demo. O nome sempre leva à apresentação. */
export function Topo({ idioma, children }: { idioma: Idioma; children: ReactNode }) {
  return (
    <header className="topo">
      <a className="marca" href={`/${idioma}`}>
        <Image src={MARCA.logo} alt={MARCA.empresa} width={36} height={36} unoptimized />
        <span>Metric Investigator</span>
      </a>
      <div>{children}</div>
    </header>
  )
}
