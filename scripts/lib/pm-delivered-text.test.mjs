import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  commentBody,
  deliveredKey,
  deliveredKeys,
  firstLine,
  mergedNumber,
  repeatLine,
} from "./pm-delivered-text.mjs";

const PROJECTS = ["ATEAM"];

describe("deliveredKeys", () => {
  it("takes a line that is exactly Delivers and a key", () => {
    assert.deepEqual(deliveredKeys("Delivers ATEAM-92\n\nWhat it does."), [
      "ATEAM-92",
    ]);
  });

  it("allows whitespace around the line and CRLF line ends", () => {
    assert.deepEqual(deliveredKeys("Intro\r\n  Delivers ATEAM-1 \t\r\nEnd"), [
      "ATEAM-1",
    ]);
  });

  it("ignores an empty template line", () => {
    assert.deepEqual(deliveredKeys("Delivers ATEAM-\n\n- [ ] box"), []);
  });

  it("ignores a key inside a backtick fence", () => {
    assert.deepEqual(deliveredKeys("```\nDelivers ATEAM-1\n```\n"), []);
  });

  it("ignores a key inside a tilde fence, and a longer fence is closed only by an equal or longer one", () => {
    assert.deepEqual(deliveredKeys("~~~md\nDelivers ATEAM-1\n~~~\n"), []);
    assert.deepEqual(
      deliveredKeys(
        "````\n```\nDelivers ATEAM-1\n```\n````\nDelivers ATEAM-2",
      ),
      ["ATEAM-2"],
    );
  });

  it("ignores a key inside a multi-line HTML comment, and counts the line after it", () => {
    assert.deepEqual(
      deliveredKeys("<!--\nDelivers ATEAM-1\n-->\nDelivers ATEAM-2"),
      ["ATEAM-2"],
    );
    assert.deepEqual(deliveredKeys("<!-- Delivers ATEAM-1 -->"), []);
  });

  it("treats an unclosed comment as hiding the rest", () => {
    assert.deepEqual(deliveredKeys("<!-- never closed\nDelivers ATEAM-1"), []);
  });

  it("ignores a comment marker inside a fence", () => {
    assert.deepEqual(deliveredKeys("```\n<!--\n```\nDelivers ATEAM-2"), [
      "ATEAM-2",
    ]);
  });

  it("ignores a quoted line, a list item, an indented code line and running text", () => {
    for (const body of [
      "> Delivers ATEAM-1",
      "- Delivers ATEAM-1",
      "    Delivers ATEAM-1",
      "\tDelivers ATEAM-1",
      "This Delivers ATEAM-1 soon",
      "Delivers ATEAM-1 and more",
      "delivers ATEAM-1",
    ]) {
      assert.deepEqual(deliveredKeys(body), [], body);
    }
  });

  it("ignores a key that does not fit the pattern", () => {
    for (const key of [
      "ateam-1",
      "ATEAM-0",
      "ATEAM-01",
      "A-1",
      "ATEAM-1234567890",
      "TOOLONGKEYS1-1",
    ]) {
      assert.deepEqual(deliveredKeys(`Delivers ${key}`), [], key);
    }
  });

  it("counts the same key on two lines once", () => {
    assert.deepEqual(deliveredKeys("Delivers ATEAM-1\nDelivers ATEAM-1"), [
      "ATEAM-1",
    ]);
  });
});

describe("deliveredKey", () => {
  it("gives the one key", () => {
    assert.deepEqual(deliveredKey("Delivers ATEAM-1", PROJECTS), {
      key: "ATEAM-1",
    });
  });

  it("gives a reason, not a key, for none, several or another project", () => {
    assert.deepEqual(deliveredKey("nothing", PROJECTS), {
      reason: "no-delivers-line",
    });
    assert.deepEqual(
      deliveredKey("Delivers ATEAM-1\nDelivers ATEAM-2", PROJECTS),
      { reason: "several-keys" },
    );
    assert.deepEqual(deliveredKey("Delivers HOME-1", PROJECTS), {
      reason: "project-not-listed",
    });
  });

  it("never reads the title or a key elsewhere in the body", () => {
    assert.deepEqual(deliveredKey("See ATEAM-9 and Refs ATEAM-3", PROJECTS), {
      reason: "no-delivers-line",
    });
  });
});

describe("the comment", () => {
  const url = "https://github.com/o/r/pull/7";

  it("holds only the repeat line and the pull request's number", () => {
    assert.equal(
      commentBody("main", { url, number: 7 }),
      "Merged into main: https://github.com/o/r/pull/7\n\nPull request #7",
    );
    assert.equal(
      firstLine(commentBody("main", { url, number: 7 })),
      repeatLine("main", url),
    );
  });

  it("writes no other text of the pull request, whatever it is given", () => {
    const text = commentBody("main", {
      url,
      number: 7,
      title: "HOSTILE-TITLE",
      body: "HOSTILE-BODY",
    });
    assert.ok(!text.includes("HOSTILE"));
  });
});

describe("mergedNumber", () => {
  it("reads a merge commit's first line", () => {
    assert.equal(
      mergedNumber("Merge pull request #143 from owner/chore/x\n\nTitle"),
      143,
    );
    assert.equal(mergedNumber("Merge pull request #0 from o/b"), null);
    assert.equal(mergedNumber("Merge branch 'main' into x"), null);
    assert.equal(mergedNumber("first\nMerge pull request #4 from o/b"), null);
  });

  it("reads (#N) at the end of a squash commit's first line only", () => {
    assert.equal(mergedNumber("feat: x (#123)\n\nbody (#9)"), 123);
    assert.equal(mergedNumber("feat: x (#123) more"), null);
    assert.equal(mergedNumber("fix: direct"), null);
    assert.equal(mergedNumber("first\nsecond (#4)"), null);
    assert.equal(mergedNumber(undefined), null);
  });
});
