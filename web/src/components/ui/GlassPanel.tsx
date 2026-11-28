import type { HTMLAttributes } from 'react'

type Props = HTMLAttributes<HTMLElement> & {
  as?: 'div' | 'section' | 'aside' | 'nav' | 'form' | 'p'
}

// Frosted card: `glass` utility + 16px radius. Override alpha with className "[--glass-alpha:.74]".
export default function GlassPanel({ as: Tag = 'div', className = '', ...rest }: Props) {
  return <Tag className={`glass rounded-panel ${className}`} {...rest} />
}
