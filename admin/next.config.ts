import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // 启用 standalone 输出（用于 Docker 优化）
  output: 'standalone',
  
  // 注意：API 代理通过 Next.js API Routes 实现（app/api/[...path]/route.ts）
  // 这样可以自动处理认证和跨域问题
};

export default nextConfig;
