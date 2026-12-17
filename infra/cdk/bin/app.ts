import { App, type Environment, Tags, Validations } from "aws-cdk-lib";
import { AwsSolutionsChecks } from "cdk-nag";
import { BaseStack } from "../lib/base-stack.ts";
import { GitHubOidcStack } from "../lib/github-oidc-stack.ts";

const app = new App();

// アカウントとリージョンは AWS プロファイル（mise の [env] の AWS_PROFILE）から解決する。
// どちらかが取れないときは環境非依存のスタックとして synth する。
const account = process.env.CDK_DEFAULT_ACCOUNT;
const region = process.env.CDK_DEFAULT_REGION;
const env: Environment | undefined = account && region ? { account, region } : undefined;

const stack = new BaseStack(app, "BaseStack", {
  ...(env ? { env } : {}),
  description: "Base resources of the dev environment template",
});

// GitHub Actions 用の OIDC ロール。人が一度だけ `mise run cdk -- deploy GitHubOidcStack` する（ADR-0016）
// リポジトリ名などは cdk.json の context（github:*）で変える
const oidc = new GitHubOidcStack(app, "GitHubOidcStack", {
  ...(env ? { env } : {}),
  description: "OIDC roles for GitHub Actions (cdk deploy / cdk diff)",
  repository: String(app.node.tryGetContext("github:repository")),
  deployEnvironment: String(app.node.tryGetContext("github:deployEnvironment") ?? "dev"),
  ...(app.node.tryGetContext("github:oidcProviderArn")
    ? { existingProviderArn: String(app.node.tryGetContext("github:oidcProviderArn")) }
    : {}),
});

for (const s of [stack, oidc]) {
  Tags.of(s).add("managed-by", "cdk");
}

// AWS Solutions のベストプラクティス検査。違反があると synth が失敗する（cdk-nag v3 は CDK の policy validation として動く）
Validations.of(app).addPlugins(new AwsSolutionsChecks(app, { verbose: true }));
