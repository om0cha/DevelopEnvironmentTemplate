import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["test/**/*.test.ts"],
    // CDK の synth は重いので余裕を持たせる
    testTimeout: 30_000,
  },
});
