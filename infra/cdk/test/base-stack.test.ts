import { App, Validations } from "aws-cdk-lib";
import { Template } from "aws-cdk-lib/assertions";
import { AwsSolutionsChecks } from "cdk-nag";
import { describe, expect, it } from "vitest";
import { BaseStack } from "../lib/base-stack.ts";

function build() {
  const app = new App();
  const stack = new BaseStack(app, "BaseStack");
  return { app, stack, template: Template.fromStack(stack) };
}

describe("BaseStack", () => {
  it("バケットは暗号化され、公開アクセスを遮断する", () => {
    const { template } = build();
    template.hasResourceProperties("AWS::S3::Bucket", {
      BucketEncryption: {
        ServerSideEncryptionConfiguration: [
          { ServerSideEncryptionByDefault: { SSEAlgorithm: "AES256" } },
        ],
      },
      PublicAccessBlockConfiguration: {
        BlockPublicAcls: true,
        BlockPublicPolicy: true,
        IgnorePublicAcls: true,
        RestrictPublicBuckets: true,
      },
      VersioningConfiguration: { Status: "Enabled" },
    });
  });

  it("スタックを削除してもバケットは残る", () => {
    const { template } = build();
    template.hasResource("AWS::S3::Bucket", { DeletionPolicy: "Retain" });
  });

  it("cdk-nag (AwsSolutions) の検査を通る", () => {
    const app = new App();
    new BaseStack(app, "BaseStack");
    Validations.of(app).addPlugins(new AwsSolutionsChecks(app));
    expect(() => app.synth()).not.toThrow();
  });

  it("テンプレートが意図せず変わっていない（意図した変更なら `pnpm run test -u` で更新）", () => {
    const { template } = build();
    expect(template.toJSON()).toMatchSnapshot();
  });
});
