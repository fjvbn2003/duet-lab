"""Explain why the film and an operator's file listing can differ."""

from html import escape


def versions(clients, lang):
    def t(korean, english):
        return korean if lang == "ko" else english

    source = "https://github.com/fjvbn2003/sqliteduet/blob/"
    rows = []
    codes = []
    for client, label in zip(clients, [
        t("RC2 영상", "RC2 film"),
        t("실습 묶음", "Lab kit"),
        t("정리 기능 추가", "Cleanup change"),
    ]):
        rev = client["commit"]
        code = f"<code>{rev[:8]}</code>"
        codes.append(code)
        note = t("작업 폴더가 남았습니다.", "The working directory remained.")
        if client["result"] == "cleaned":
            note = t("작업 폴더가 지워졌습니다.", "The working directory was removed.")
        rows.append(
            f'<li data-size="{client["bytes"]}" data-note="{escape(note)}">'
            f'<a href="{source}{rev}/bin/sqliteduet" rel="noreferrer">{code} · {label}</a>'
            f'<code class="hash">{client["sha256"]}</code></li>'
        )

    question = t("영상에 나온 image 파일이 없어요", "Where did the extra file go?")
    line = t("세 실행 파일 모두 <code>sqliteduet 0.2.0</code>으로 표시됩니다. 같은 시점에 중단해도 작업 폴더를 정리하는 방식이 다릅니다.",
             "All three builds report <code>sqliteduet 0.2.0</code>. Stop them at the same point and you may see different files.")
    first = t("영상에 쓴 RC2와 실습 묶음에서는 <code>.sqliteduet-*/image</code>가 남았습니다. "
              "<code>B.db</code>가 생긴 뒤에는 두 이름이 같은 파일을 가리켰습니다. 둘 다 그대로 두세요.",
              "RC2 and the lab kit left <code>.sqliteduet-*/image</code> behind. Once <code>B.db</code> appeared, "
              "both names pointed to the same file. Leave both paths untouched.")
    last = t("작업 폴더는 사라졌습니다. 이미 저장한 <code>B.db</code>는 그대로 남았고, 검증 기록이 없을 때는 복원을 거부했습니다.",
             "The working directory disappeared. An existing <code>B.db</code> stayed in place. "
             "Without a receipt, restore still refused the file.")
    caveat = t("각 파일로 60회씩 시험했습니다. <code>SIGTERM</code>과 <code>SIGHUP</code>을 보냈습니다. "
               "<code>SIGKILL</code>이나 정전 뒤에도 정리된다고 가정하지 마세요.",
               "We sent <code>SIGTERM</code> or <code>SIGHUP</code> in 60 trials per build. "
               "Don’t count on cleanup after <code>SIGKILL</code> or a power cut.")
    hint = t("압축을 풀고 <code>sqliteduet/bin/sqliteduet</code> 파일을 고르세요. 이 브라우저에서 파일의 SHA-256만 계산합니다. "
             "파일을 실행하거나 전송하지 않습니다.",
             "Extract the kit and select <code>sqliteduet/bin/sqliteduet</code>. The browser computes its SHA-256 locally. "
             "It doesn’t run or upload the file.")
    label = t("sqliteduet 파일 선택", "Choose a sqliteduet file")
    alt = t("직접 비교할 때는 sqliteduet 소스 폴더에서 실행하세요.", "To compare by hand, run this in the sqliteduet source directory.")
    return f'''<section class="versions" id="version-{lang}" aria-labelledby="version-title-{lang}">
<h2 id="version-title-{lang}" tabindex="-1">{question}</h2>
<p>{line}</p>
<div class="findings">
<div><h3>{codes[0]} &nbsp;·&nbsp; {codes[1]}</h3><p>{first}</p></div>
<div><h3>{codes[2]}</h3><p>{last}</p></div>
</div>
<p class="limits">{caveat}</p>
<div class="local" hidden>
<p id="privacy-{lang}">{hint}</p>
<button type="button" aria-describedby="privacy-{lang}">{label}</button>
<input type="file" hidden autocomplete="off" aria-label="{label}">
<output class="identified" role="status" aria-atomic="true"></output>
</div>
<details class="checksums">
<summary>{t("세 파일의 SHA-256 보기", "Show all three SHA-256 digests")}</summary>
<p>{alt}</p>
<p><code>shasum -a 256 bin/sqliteduet</code> {t("또는", "or")} <code>sha256sum bin/sqliteduet</code></p>
<ul>{''.join(rows)}</ul>
</details>
</section>'''
