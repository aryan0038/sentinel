import Nav from "@/components/Nav";
import NetworkCanvas from "@/components/NetworkCanvas";

export default function PlatformLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="relative min-h-screen">
      <div className="fixed inset-0 -z-0 opacity-40"><NetworkCanvas density={0.5} /></div>
      <div className="pointer-events-none fixed inset-0 grid-bg opacity-60" />
      <Nav />
      <div className="relative z-10 mx-auto max-w-[1180px] px-5 pb-24 pt-28">{children}</div>
      <footer className="relative z-10 border-t border-line py-8 text-center text-[11.5px] text-dim">
        SENTINEL · Explainable anomaly detection on AWS CloudTrail · Research prototype — replay of recorded public datasets, not a live monitor.
      </footer>
    </div>
  );
}
