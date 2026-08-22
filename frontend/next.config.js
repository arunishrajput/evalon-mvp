/** @type {import('next').NextConfig} */
const nextConfig = {
  // eslint-config-next isn't a declared Phase 10 dependency; don't let `next
  // build` block on installing it.
  eslint: { ignoreDuringBuilds: true },
};

module.exports = nextConfig;
