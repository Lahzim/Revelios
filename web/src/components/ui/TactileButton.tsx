import type { ComponentProps } from 'react'
import Button from './Button'
import './ui.css'

// Next-step button: a Button with a 4px bottom lip that it presses into.
export default function TactileButton({ className = '', ...rest }: ComponentProps<typeof Button>) {
  return <Button size="lg" className={`tactile ${className}`} {...rest} />
}
