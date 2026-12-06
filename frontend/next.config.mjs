// Set NEXT_PUBLIC_STATIC_EXPORT=1 (+ NEXT_PUBLIC_BASE_PATH=/ViralCut-AI) to build for GitHub Pages.
const isStatic = process.env.NEXT_PUBLIC_STATIC_EXPORT === "1";
export default {
  ...(isStatic ? { output: "export", trailingSlash: true, images: { unoptimized: true } } : {}),
  basePath: process.env.NEXT_PUBLIC_BASE_PATH || "",
};
