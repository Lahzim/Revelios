import { useEffect, useRef, useState } from 'react'
import Button from '../ui/Button'
import Modal from '../ui/Modal'
import { fromText, type SavedSession } from './savedSession'

const MAX_BYTES = 1024 * 1024

async function read(file: File): Promise<SavedSession> {
  if (!file.name.toLowerCase().endsWith('.txt')) throw Error('Text files only (.txt).')
  if (file.size > MAX_BYTES) throw Error('This file is too large. Choose a .txt file up to 1 MB.')
  const session = fromText(await file.text())
  if (!session) throw Error('This file isn’t a conversation saved by Revelios.')
  return session
}

function DropZone({ onOpen }: { onOpen: (session: SavedSession) => void }) {
  const input = useRef<HTMLInputElement>(null)
  const [error, setError] = useState('')
  const open = (file?: File) => {
    if (!file) return
    setError('')
    read(file).then(onOpen, (e: unknown) => setError(e instanceof Error ? e.message : 'This file could not be read.'))
  }
  const latest = useRef(open)
  latest.current = open
  // On window: a file dropped next to the zone would otherwise replace the page.
  useEffect(() => {
    const over = (e: DragEvent) => e.preventDefault()
    const drop = (e: DragEvent) => {
      e.preventDefault()
      latest.current(e.dataTransfer?.files[0])
    }
    window.addEventListener('dragover', over)
    window.addEventListener('drop', drop)
    return () => {
      window.removeEventListener('dragover', over)
      window.removeEventListener('drop', drop)
    }
  }, [])

  return (
    <>
      <div className="flex flex-col items-center gap-2.5 rounded-[14px] border-2 border-dashed border-hairline-input bg-canvas-soft px-5 py-10 text-center">
        <svg aria-hidden="true" width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="var(--color-primary)" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8zM14 3v5h5M9 13h6M9 17h4" />
        </svg>
        <span className="text-[17px]">Drag a saved conversation here</span>
        <span className="text-sm text-ink-secondary">Text files only (.txt) — that’s what Download saves.</span>
        <Button variant="dark" className="mt-1.5" onClick={() => input.current?.click()}>Choose file</Button>
        <input
          ref={input}
          type="file"
          accept=".txt,text/plain"
          hidden
          onChange={(e) => {
            open(e.target.files?.[0])
            e.target.value = '' // so the same file can be picked again
          }}
        />
      </div>
      {error && <p role="alert" className="m-0 text-sm text-ink">{error}</p>}
    </>
  )
}

export default function SavedSessionModal({ open, onClose, onOpen }: { open: boolean; onClose: () => void; onOpen: (session: SavedSession) => void }) {
  return (
    <Modal open={open} onClose={onClose} labelledBy="saved-session-title" className="max-w-[560px]">
      <div className="flex flex-col gap-4 p-[30px]">
        <h2 id="saved-session-title" className="m-0 pr-10 text-[26px] font-light tracking-[-0.4px]">Open a saved session</h2>
        <DropZone onOpen={onOpen} />
      </div>
    </Modal>
  )
}
