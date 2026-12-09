import { Brand } from "@/components/brand";

const LINES = ["让图开口，", "让话成片。"];

export function AuthAside() {
  return (
    <section className="relative hidden overflow-hidden bg-brand p-11 lg:flex lg:flex-col">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            "radial-gradient(120% 90% at 8% 0%, rgba(169,133,90,0.28) 0%, rgba(169,133,90,0) 55%), linear-gradient(160deg, #1f4a3d 0%, #163228 58%, #10241d 100%)",
        }}
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 opacity-[0.18]"
        style={{
          backgroundImage: "radial-gradient(rgba(247,243,236,0.65) 1px, transparent 1px)",
          backgroundSize: "22px 22px",
          WebkitMaskImage: "radial-gradient(110% 85% at 20% 10%, #000 20%, transparent 75%)",
          maskImage: "radial-gradient(110% 85% at 20% 10%, #000 20%, transparent 75%)",
        }}
      />

      <div className="relative">
        <Brand href="/" tone="inverse" />
      </div>

      <div className="relative flex flex-1 flex-col justify-center">
        <p className="flex items-center gap-2 text-[11px] font-medium tracking-[0.3em] text-brass">
          <span aria-hidden="true" className="h-px w-6 bg-brass/60" />
          从图到片
        </p>

        <h1 className="mt-6 font-display text-[44px] font-normal leading-[1.28] text-canvas">
          {LINES.map((line, index) => (
            <span className="block" key={line}>
              {line.split("").map((char, charIndex) => (
                <span
                  className={char === "图" || char === "话" ? "text-brass-soft" : undefined}
                  key={`${index}-${charIndex}`}
                >
                  {char}
                </span>
              ))}
            </span>
          ))}
        </h1>

        <p className="mt-6 max-w-[320px] text-[13px] leading-7 text-canvas/60">
          一张商品图生成可发布的详情页，一段真人视频生成口播成片。素材录一次，反复用。
        </p>

        <div className="mt-8 flex items-center gap-3 text-[12px] tracking-wide text-canvas/70">
          <span aria-hidden="true" className="h-px w-7 bg-brass/60" />
          <span>商品详情页</span>
          <span aria-hidden="true" className="h-2.5 w-px bg-canvas/20" />
          <span>数字人口播</span>
        </div>
      </div>

      <div className="relative flex items-center gap-3 pt-6">
        <span aria-hidden="true" className="h-px flex-1 bg-canvas/15" />
        <span className="whitespace-nowrap text-[11px] tracking-[0.16em] text-canvas/45">一份素材，两种成片</span>
      </div>
    </section>
  );
}
