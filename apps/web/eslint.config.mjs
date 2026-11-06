import next from "eslint-config-next/core-web-vitals";

const fetchBan = [
  {
    selector: "CallExpression[callee.name='fetch']",
    message: "fetch() lives only in src/lib/api/client.ts. Add a typed call there instead.",
  },
  {
    selector: "CallExpression[callee.property.name='fetch']",
    message: "fetch() lives only in src/lib/api/client.ts. Add a typed call there instead.",
  },
];

const config = [
  { ignores: [".next/**", "node_modules/**", "next-env.d.ts"] },
  ...next,
  {
    files: ["src/**/*.{js,jsx,ts,tsx}"],
    rules: {
      "no-restricted-syntax": ["error", ...fetchBan],
    },
  },
  {
    files: ["src/lib/api/client.ts"],
    rules: {
      "no-restricted-syntax": "off",
    },
  },
];

export default config;
