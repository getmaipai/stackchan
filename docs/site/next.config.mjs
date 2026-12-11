import { createMDX } from 'fumadocs-mdx/next';

const withMDX = createMDX();

/** @type {import('next').NextConfig} */
const config = {
  output: 'export',
  // GitHub Pages serves a project site under /<repo>. Set DOCS_BASE_PATH for it.
  basePath: process.env.DOCS_BASE_PATH || '',
  env: { NEXT_PUBLIC_BASE_PATH: process.env.DOCS_BASE_PATH || '' },
  reactStrictMode: true,
  images: { unoptimized: true },
};

export default withMDX(config);
