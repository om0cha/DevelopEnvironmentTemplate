---
status: accepted
date: 2026-12-16
deciders: [om0cha]
---

# 0005. Windows はネイティブで対応し、補助スクリプトは Python で書く

## 背景と課題

開発は Mac と Windows の両方で行います。Windows で WSL2 を前提にするか、ネイティブで動かすかを決める必要がありました。

## 判断の軸

- Windows 側の IDE やファイルとの連携のしやすさ
- スクリプトやフックが両 OS で同じように動くこと

## 検討した選択肢

1. Windows ネイティブ対応。補助スクリプトとフックは Python（`uv run`）か mise タスクで書く
2. WSL2 を前提にし、bash で書く

## 決定

選択肢 1 を採用する。

- フック・補助スクリプトは bash ではなく Python で書き、`uv run` か mise タスクから呼ぶ
- 改行は `.gitattributes` で LF に固定する
- シンボリックリンクに依存しない（Windows では開発者モードや `core.symlinks` が必要になるため）。
  複製が必要な箇所は同期タスクで作る
- Claude Code は Windows では Git for Windows を前提にする

### 結果

- 良い点: Windows 側の IDE とファイルをそのまま使える
- 悪い点: bash に比べてスクリプトが少し冗長になり、起動が数百 ms 遅い
- 見直す条件: 必須ツールが Windows ネイティブで動かなくなった場合
