// Proxy the API so the browser sees one origin and the session cookie stays strict
const api = process.env.API_URL ?? "http://127.0.0.1:8000";

export default {
  output: "standalone",
  rewrites: async () => [{ source: "/api/:path*", destination: `${api}/api/:path*` }],
};
