import { RemovalPolicy, Stack, type StackProps, Validations } from "aws-cdk-lib";
import { BlockPublicAccess, Bucket, BucketEncryption } from "aws-cdk-lib/aws-s3";
import type { Construct } from "constructs";

/**
 * テンプレートの動作確認用スタック。
 * 安全側の既定値を持つ S3 バケットを 1 つだけ定義する。実プロジェクトでは置き換えてよい。
 */
export class BaseStack extends Stack {
  readonly artifactBucket: Bucket;

  constructor(scope: Construct, id: string, props?: StackProps) {
    super(scope, id, props);

    this.artifactBucket = new Bucket(this, "ArtifactBucket", {
      encryption: BucketEncryption.S3_MANAGED,
      blockPublicAccess: BlockPublicAccess.BLOCK_ALL,
      enforceSSL: true,
      versioned: true,
      removalPolicy: RemovalPolicy.RETAIN,
    });

    // cdk-nag の指摘を受け入れる（抑止する）ときは、必ず理由を書く（レビューで判断できるように）
    Validations.of(this.artifactBucket).acknowledge({
      id: "AwsSolutions-S1",
      reason:
        "テンプレートの見本用バケット。実プロジェクトではアクセスログ用バケットを用意して有効にする",
    });
  }
}
