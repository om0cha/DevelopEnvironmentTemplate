import { Duration, Stack, type StackProps } from "aws-cdk-lib";
import {
  type IOidcProvider,
  OidcProviderNative,
  OpenIdConnectPrincipal,
  PolicyStatement,
  Role,
} from "aws-cdk-lib/aws-iam";
import type { Construct } from "constructs";

const ISSUER = "token.actions.githubusercontent.com";

export interface GitHubOidcStackProps extends StackProps {
  /** `<owner>/<name>`。このリポジトリの GitHub Actions だけがロールを使える */
  readonly repository: string;
  /** デプロイを許す GitHub の environment 名（deploy.yml の `environment:`） */
  readonly deployEnvironment: string;
  /** アカウントに GitHub の OIDC プロバイダーが既にあればその ARN。なければこのスタックで作る */
  readonly existingProviderArn?: string;
  /** cdk bootstrap の qualifier（既定の hnb659fds） */
  readonly bootstrapQualifier?: string;
}

/**
 * GitHub Actions が長期のアクセスキーなしで AWS を使うための OIDC ロール（ADR-0016）。
 *
 * - deploy ロール: 指定した environment のジョブだけが使える。cdk bootstrap のロールを引き受けて `cdk deploy` する
 * - diff ロール: PR のジョブが使える。bootstrap の lookup ロール（読み取り）だけを引き受けて `cdk diff` する
 *
 * どちらも自分では何も変更できず、変更は CloudFormation（bootstrap の実行ロール）が行う。
 * このスタック自体は人が一度だけデプロイする（エージェントと CI はデプロイしない）。
 */
export class GitHubOidcStack extends Stack {
  readonly deployRole: Role;
  readonly diffRole: Role;

  constructor(scope: Construct, id: string, props: GitHubOidcStackProps) {
    super(scope, id, props);

    const provider: IOidcProvider = props.existingProviderArn
      ? OidcProviderNative.fromOidcProviderArn(this, "Provider", props.existingProviderArn)
      : new OidcProviderNative(this, "Provider", {
          url: `https://${ISSUER}`,
          clientIds: ["sts.amazonaws.com"],
        });

    const qualifier = props.bootstrapQualifier ?? "hnb659fds";
    const bootstrapRole = (kind: string) =>
      `arn:${this.partition}:iam::${this.account}:role/cdk-${qualifier}-${kind}-role-${this.account}-${this.region}`;
    const principal = (subject: string) =>
      new OpenIdConnectPrincipal(provider, {
        StringEquals: {
          [`${ISSUER}:aud`]: "sts.amazonaws.com",
          [`${ISSUER}:sub`]: `repo:${props.repository}:${subject}`,
        },
      });

    this.deployRole = new Role(this, "DeployRole", {
      // IAM の説明文は ASCII のみ（cfn-lint E3031）
      description: `Used by GitHub Actions (${props.repository}, environment ${props.deployEnvironment}) for cdk deploy`,
      assumedBy: principal(`environment:${props.deployEnvironment}`),
      maxSessionDuration: Duration.hours(1),
    });
    this.deployRole.addToPolicy(
      new PolicyStatement({
        actions: ["sts:AssumeRole"],
        resources: ["deploy", "file-publishing", "image-publishing", "lookup"].map(bootstrapRole),
      }),
    );

    this.diffRole = new Role(this, "DiffRole", {
      description: `Used by GitHub Actions (${props.repository}, pull_request) for cdk diff (read only)`,
      assumedBy: principal("pull_request"),
      maxSessionDuration: Duration.hours(1),
    });
    this.diffRole.addToPolicy(
      new PolicyStatement({ actions: ["sts:AssumeRole"], resources: [bootstrapRole("lookup")] }),
    );
  }
}
