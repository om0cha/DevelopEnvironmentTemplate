import { App } from "aws-cdk-lib";
import { Match, Template } from "aws-cdk-lib/assertions";
import { describe, expect, it } from "vitest";
import { GitHubOidcStack } from "../lib/github-oidc-stack.ts";

const env = { account: "111111111111", region: "ap-northeast-1" };

function synth(existingProviderArn?: string): Template {
  const app = new App();
  const stack = new GitHubOidcStack(app, "Oidc", {
    env,
    repository: "acme/app",
    deployEnvironment: "dev",
    ...(existingProviderArn ? { existingProviderArn } : {}),
  });
  return Template.fromStack(stack);
}

function trustSubject(template: Template, description: string): unknown {
  const roles = template.findResources("AWS::IAM::Role", {
    Properties: { Description: Match.stringLikeRegexp(description) },
  });
  const [role] = Object.values(roles);
  return role?.Properties.AssumeRolePolicyDocument.Statement[0].Condition.StringEquals[
    "token.actions.githubusercontent.com:sub"
  ];
}

describe("GitHubOidcStack", () => {
  it("creates the GitHub OIDC provider", () => {
    synth().hasResourceProperties("AWS::IAM::OIDCProvider", {
      Url: "https://token.actions.githubusercontent.com",
      ClientIdList: ["sts.amazonaws.com"],
    });
  });

  it("reuses an existing provider", () => {
    synth(
      "arn:aws:iam::111111111111:oidc-provider/token.actions.githubusercontent.com",
    ).resourceCountIs("AWS::IAM::OIDCProvider", 0);
  });

  it("limits the deploy role to the environment and the diff role to pull requests", () => {
    const template = synth();
    expect(trustSubject(template, "cdk deploy")).toBe("repo:acme/app:environment:dev");
    expect(trustSubject(template, "cdk diff")).toBe("repo:acme/app:pull_request");
  });

  it("only lets the roles assume cdk bootstrap roles, without wildcards", () => {
    const policies = synth().findResources("AWS::IAM::Policy");
    const statements = Object.values(policies).flatMap(
      (p) => p.Properties.PolicyDocument.Statement,
    );
    expect(statements.length).toBe(2);
    for (const s of statements) {
      expect(s.Action).toBe("sts:AssumeRole");
      expect(JSON.stringify(s.Resource)).not.toContain("*");
      expect(JSON.stringify(s.Resource)).toContain("cdk-hnb659fds-");
    }
    const diff = statements.find(
      (s) => JSON.stringify(s.Resource).includes("lookup") && !Array.isArray(s.Resource),
    );
    expect(JSON.stringify(diff?.Resource)).not.toContain("deploy-role");
  });
});
