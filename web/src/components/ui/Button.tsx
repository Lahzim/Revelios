import type { ButtonHTMLAttributes } from 'react'
import { navigate, type Route } from '../../app/router'

type Variant = 'primary' | 'secondary' | 'dark'
type Size = 'md' | 'lg' | 'talk'

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant
  size?: Size
  to?: Route // internal link: calls navigate(to) after onClick (unless onClick called preventDefault)
}

const VARIANT: Record<Variant, string> = {
  primary: 'border-0 bg-primary text-white',
  secondary: 'border border-primary bg-white text-primary',
  dark: 'border-0 bg-brand-dark text-white',
}

const SIZE: Record<Size, string> = {
  md: 'min-h-11 px-5 text-[15px]', // 44px
  lg: 'min-h-12 px-[22px] text-base', // 48px
  talk: 'min-h-[60px] gap-2.5 px-8 text-[17px]', // hold-to-talk
}

// Always a pill. Defaults to type="button" so it never submits a surrounding <form> by accident.
export default function Button({ variant = 'primary', size = 'md', to, type = 'button', className = '', onClick, ...rest }: Props) {
  return (
    <button
      type={type}
      className={`inline-flex cursor-pointer items-center justify-center gap-2 rounded-full font-normal transition-[transform,background-color] duration-150 active:scale-[.97] disabled:cursor-not-allowed disabled:opacity-50 ${VARIANT[variant]} ${SIZE[size]} ${className}`}
      onClick={(e) => {
        onClick?.(e)
        if (to && !e.defaultPrevented) navigate(to)
      }}
      {...rest}
    />
  )
}
