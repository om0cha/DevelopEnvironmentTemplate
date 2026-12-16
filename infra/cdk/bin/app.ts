import { App, type Environment, Tags, Validations } from "aws-cdk-lib";
import { AwsSolutionsChecks } from "cdk-nag";
import { BaseStack } from "../lib/base-stack.ts";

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

Tags.of(stack).add("managed-by", "cdk");

// AWS Solutions のベストプラクティス検査。違反があると synth が失敗する（cdk-nag v3 は CDK の policy validation として動く）
Validations.of(app).addPlugins(new AwsSolutionsChecks(app, { verbose: true }));
