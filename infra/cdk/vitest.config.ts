import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["test/**/*.test.ts"],
    // CDK の synth は重いので余裕を持たせる
    testTimeout: 30_000,
    // ガイドブック 1.6.5 のカバレッジ目標を CDK にも当てる（ADR-0018）。
    // CDK のコードは分岐が少なく、テストで synth すれば行はほぼ全部通る。全体の割合は品質をあまり表さないので、
    // ファイルごと（perFile）に下限を置き、テストを 1 本も書いていないスタックを見つけるのに使う
    coverage: {
      enabled: true,
      provider: "v8",
      include: ["lib/**/*.ts"],
      reporter: ["text-summary"],
      thresholds: { perFile: true, lines: 80 },
    },
  },
});
