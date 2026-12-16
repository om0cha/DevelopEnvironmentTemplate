import { App, type Environment, Tags } from "aws-cdk-lib";
import { BaseStack } from "../lib/base-stack.ts";

const app = new App();

// アカウントとリージョンは AWS プロファイル（P2 で mise の [env] から渡す）から解決する。
// どちらかが取れないときは環境非依存のスタックとして synth する。
const account = process.env.CDK_DEFAULT_ACCOUNT;
const region = process.env.CDK_DEFAULT_REGION;
const env: Environment | undefined = account && region ? { account, region } : undefined;

const stack = new BaseStack(app, "BaseStack", {
  ...(env ? { env } : {}),
  description: "Base resources of the dev environment template",
});

Tags.of(stack).add("managed-by", "cdk");
