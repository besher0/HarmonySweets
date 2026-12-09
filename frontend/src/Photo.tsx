import { useState, useEffect } from "react";
function responsiveSource(src: string, width: number) {
  const match = src.match(
    /^(https:\/\/res\.cloudinary\.com\/[A-Za-z0-9_-]+\/image\/upload\/)(v\d+\/[^?#]+)$/,
  );
  return match
    ? match[1] + "f_auto,q_auto,c_limit,w_" + width + "/" + match[2]
    : src;
}
export function Photo({
  src,
  alt,
  hero = false,
  sizes = "(max-width: 720px) 50vw, (max-width: 1200px) 33vw, 420px",
}: {
  src: string;
  alt: string;
  hero?: boolean;
  sizes?: string;
}) {
  const [bad, setBad] = useState(false),
    [original, setOriginal] = useState(false);
  useEffect(() => {
    setBad(false);
    setOriginal(false);
  }, [src]);
  const optimized = !original && responsiveSource(src, 640) !== src;
  const srcSet = optimized
    ? [320, 640, 960, 1200]
        .map((w) => responsiveSource(src, w) + " " + w + "w")
        .join(", ")
    : undefined;
  return src && !bad ? (
    <img
      src={optimized ? responsiveSource(src, 640) : src}
      srcSet={srcSet}
      sizes={srcSet ? sizes : undefined}
      alt={alt}
      loading={hero ? "eager" : "lazy"}
      decoding="async"
      onError={() => {
        if (optimized) setOriginal(true);
        else setBad(true);
      }}
    />
  ) : (
    <div className="photo-placeholder">
      <svg
        viewBox="0 0 64 64"
        width="46"
        height="46"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.2"
        strokeLinecap="round"
        aria-hidden="true"
      >
        <path d="M12 48h40M17 43h30l-3-18H20l-3 18ZM19 32c4 0 4 3 8 3s5-3 9-3 5 3 9 3M32 25v-8M29 15c0-3 3-6 3-6s3 3 3 6a3 3 0 0 1-6 0Z" />
      </svg>
      <span>
        {alt === "Harmony Sweets" ? "Harmony Sweets" : "Photo coming soon"}
      </span>
    </div>
  );
}
export function Bag() {
  return (
    <svg
      aria-hidden="true"
      width="19"
      height="19"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M5 8h14l1.5 13h-17L5 8Z" />
      <path d="M9 10V6a3 3 0 0 1 6 0v4" />
    </svg>
  );
}
export function Logo() {
  return (
    <div className="logo">
      <Photo src="/assets/logo.webp" alt="Harmony Sweets" />
    </div>
  );
}
