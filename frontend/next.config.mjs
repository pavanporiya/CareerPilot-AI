const server = process.env.API_INTERNAL_URL || "http://127.0.0.1:8075";
export default {
  devIndicators: false,
  experimental: { cpus: 2 },
  async rewrites() {
    return [{ source: "/api/:path*", destination: server + "/api/:path*" }];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "no-referrer" },
          {
            key: "Content-Security-Policy",
            value:
              "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline' " +
              (process.env.NODE_ENV === "development" ? "'unsafe-eval'" : "") +
              "; img-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
          },
        ],
      },
    ];
  },
};
