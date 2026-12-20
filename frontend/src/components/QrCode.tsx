import { useMemo } from "react";
import { encodeQr, qrPath } from "../lib/qr";

/** A QR code drawn as one SVG path. Always black on white with a quiet zone, whatever the theme, so phone cameras can read it. */
export function QrCode({ text, label, size = 192 }: { text: string; label: string; size?: number }) {
  const model = useMemo(() => {
    try {
      const m = encodeQr(text);
      return { path: qrPath(m), side: m.size + 8 };
    } catch {
      return null; // too long to encode: the caller still shows the typed setup key
    }
  }, [text]);
  if (!model) return null;
  return (
    <svg role="img" aria-label={label} width={size} height={size} viewBox={`0 0 ${model.side} ${model.side}`}
         shapeRendering="crispEdges" style={{ background: "#fff", borderRadius: 6, maxWidth: "100%", height: "auto" }}>
      <rect width={model.side} height={model.side} fill="#fff" />
      <path d={model.path} fill="#000" />
    </svg>
  );
}
