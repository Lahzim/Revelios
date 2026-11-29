// Still background of the D2 Choose, Practise and Finish designs (the animated mesh stays on Home).
// Parent must be `relative`; content after it should be `relative`.
export default function StaticBackground({ height = 760 }: { height?: number }) {
  return (
    <div
      aria-hidden="true"
      className="absolute inset-x-0 top-0"
      style={{
        height,
        background:
          'radial-gradient(40% 55% at 25% 0%, #f6c9f0 0%, rgba(246,201,240,0) 70%), radial-gradient(45% 60% at 75% 0%, #a9a4ff 0%, rgba(169,164,255,0) 70%), linear-gradient(180deg, #efe9ff 0%, #ffffff 100%)',
      }}
    />
  )
}
