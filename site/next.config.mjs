/** Static export: the whole site is plain HTML/JS built from one data file,
 *  so it needs no server and never sleeps. */
const nextConfig = {
  output: "export",
  images: { unoptimized: true },
};

export default nextConfig;
