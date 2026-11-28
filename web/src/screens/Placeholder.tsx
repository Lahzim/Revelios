import MeshBackground, { MESH } from '../components/ui/MeshBackground'

// Empty screen shell until each screen is rebuilt from its design-ref file.
export default function Placeholder({ title, design, mesh }: { title: string; design: string; mesh: keyof typeof MESH }) {
  return (
    <main className="relative min-h-screen overflow-hidden">
      <MeshBackground {...MESH[mesh]} />
      <div className="relative mx-auto box-border flex max-w-[1200px] flex-col gap-2 px-6 py-20">
        <span className="text-[13px] font-normal text-primary-deep">Placeholder · {design}</span>
        <h1 className="m-0 text-[48px] leading-[1.1] font-light tracking-[-0.96px]">{title}</h1>
      </div>
    </main>
  )
}
