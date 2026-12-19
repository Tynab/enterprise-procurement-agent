import type { Config } from "tailwindcss";
const config: Config = { content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"], theme: { extend: { colors: { ink: "#102A43", brand: "#2563EB", moss: "#297A58", sand: "#F59E0B" } } }, plugins: [] };
export default config;
