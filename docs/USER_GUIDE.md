# Refine Prompt Tool - User Guide

Use this guide for both the desktop UI and command line. The same instructions are provided in English, Vietnamese, and Korean.

[English](#english) | [Tiếng Việt](#tiếng-việt) | [한국어](#한국어)

Detailed setup references:

- [Ollama/local setup](./LOCAL_OLLAMA_GUIDE.md)
- [Cloud provider setup](./CLOUD_GUIDE.md)

---

## English

### What this tool does

The tool converts a raw request written in English, Vietnamese, Korean, or a mixture of those languages into a concise English brief for a coding agent.

Generated headings, explanations, requirements, constraints, questions, and instructions are English-only. Exact code, file paths, identifiers, and pasted diagnostic logs remain verbatim so technical evidence is not damaged.

You can use either interface:

| Interface | Best for | Available targets |
| --- | --- | --- |
| Desktop UI | Guided input, cloud setup, progress, cancellation, review, correction, clipboard | Ollama and configured cloud services |
| Command line | Automation, scripts, stdin, files, local workflows | Ollama or passthrough |

Cloud refinement is available through the desktop UI. The command-line refiner uses Ollama locally; it does not call cloud services.

### Start the desktop UI

Run these examples from the repository root.

Windows PowerShell:

```powershell
.\RefinePromptGate.ps1
```

Linux:

```bash
bash ./RefinePromptGate.sh
```

macOS terminal:

```bash
bash ./RefinePromptGate.sh
```

macOS Finder/double-click launcher:

```bash
./RefinePromptGate.command
```

Direct Python fallback:

```powershell
python .\refine_prompt_gate.py
```

```bash
python3 ./refine_prompt_gate.py
```

### Install the optional agent stack

The installers are included in this repository; no host-project setup script is required.

```powershell
.\scripts\install_agent_stack.ps1
```

```bash
./scripts/install_agent_stack.sh       # Linux
./scripts/install_agent_stack.command  # macOS
```

Use `python scripts/install_agent_stack.py --dry-run` to validate dependencies without installing anything.

Optional UI launch filters:

```powershell
.\RefinePromptGate.ps1 -Backend ollama
.\RefinePromptGate.ps1 -Backend cloud
.\RefinePromptGate.ps1 -Model "qwen3-coder:30b"
.\RefinePromptGate.ps1 -Raw "Fix the login failure"
```

For the shell or direct Python launcher, use Python-style options such as `--backend cloud`, `--model MODEL`, and `--raw TEXT`.

### Choose the UI language

Use **UI language** in the top-right corner and select:

- `English`
- `Tiếng Việt`
- `한국어`

Changing the UI language does not clear entered text or change the selected model. The refined brief remains English regardless of UI language.

### Configure a target

Select an available entry under **Selection**.

- **Ollama:** follow `LOCAL_OLLAMA_GUIDE.md`, start Ollama, and pull/configure a model.
- **Cloud:** click **Cloud Settings**, choose a provider, enter the service/model details and API key, then click **Save**.

Only actual configured targets appear. There is no generic or unspecified cloud entry.

If no target is available, the UI shows **Install Ollama or configure a cloud API** and disables **Refine**.

Cloud Settings entries and API keys are available to the running session. Add a target to `.userconfig` when it must persist across restarts. Do not commit API keys to source control.

### Fill the Request builder

Complete the fields in order:

1. **Goal:** State the exact result the AI should deliver.
2. **Problem:** Describe current behavior, what is broken, and what you already observed.
3. **Evidence:** Paste errors, debug logs, build output, or a stack trace. This field is optional. Its content stays under `LOG`/`ERROR`, not `TASK`.
4. **Correction:** If the previous refined brief was wrong or incomplete, explain exactly what should change. This field is optional.

Good Goal example:

```text
Fix multiplayer reconnect so a returning player restores the existing fleet instead of spawning a duplicate.
```

Good Problem example:

```text
After a network timeout, reconnect creates a second fleet. The original fleet still exists on the server.
```

Keep requirements explicit. If platform, scope, expected behavior, or acceptance criteria are unknown, leave them unknown instead of guessing.

### Refine, review, and correct

1. Choose the target.
2. Leave **Scan project (CBM)** enabled when project-aware context is useful. It fails softly if CBM is unavailable. Agent context from `AGENTS.md` and handoff/session files is scanned automatically.
3. Click **Refine** or press `Ctrl+Enter`.
4. Watch **Progress** and **Log**.
5. Use **Cancel refine** if the request is taking too long.
6. Review and edit **Refined brief in English**.
7. Click **Confirm -> Copy to clipboard** or press `Ctrl+S`.
8. Paste the result into your coding agent.

If the result is not correct, keep the existing fields, add a precise note under **Correction**, and click **Refine** again.

If a backend fails or returns only the original untranslated input, the UI leaves the refined-output area empty instead of presenting non-English text as a refined result.

### Use the command line

The CLI entry point is `refine_prompt.py`. Examples below run from the repository root.

Basic local refinement:

```powershell
python .\refine_prompt.py "Fix the spawn bug"
```

```bash
python3 ./refine_prompt.py "Fix the spawn bug"
```

Vietnamese or Korean input is accepted and refined to English:

```powershell
python .\refine_prompt.py "Sửa lỗi đăng nhập sau khi token hết hạn"
```

```bash
python3 ./refine_prompt.py "토큰 만료 후 로그인 오류를 수정해 주세요"
```

Read the prompt from stdin:

```powershell
Get-Content .\prompt.txt -Raw | python .\refine_prompt.py
```

```bash
cat ./prompt.txt | python3 ./refine_prompt.py
```

Pass diagnostic text with `--log`. It accepts text, not a filename:

```powershell
python .\refine_prompt.py "Fix the spawn bug" `
  --log (Get-Content .\error.txt -Raw)
```

```bash
python3 ./refine_prompt.py "Fix the spawn bug" \
  --log "$(cat ./error.txt)"
```

Add project context and CBM scanning:

```powershell
python .\refine_prompt.py "Fix fleet reconnect" `
  --include-agent-context `
  --scan-cbm `
  --log (Get-Content .\server.log -Raw)
```

Choose a local model:

```powershell
python .\refine_prompt.py --model "qwen3-coder:30b" "Refactor fleet loading"
```

Save stdout to a file:

```powershell
python .\refine_prompt.py "Fix fleet loading" |
  Set-Content .\refined_prompt.txt -Encoding utf8
```

```bash
python3 ./refine_prompt.py "Fix fleet loading" > refined_prompt.txt
```

### CLI options

| Option | Meaning |
| --- | --- |
| `--model MODEL`, `-m MODEL` | Ollama model name |
| `--backend ollama` | Refine with the local Ollama model; this is the default |
| `--backend none` | Passthrough/debug mode; no model translation or English-output guarantee |
| `--log TEXT` | Dedicated diagnostic dump; use shell file-reading syntax to pass a file |
| `--scan-cbm` | Add a fail-soft CBM project scan |
| `--include-agent-context` | Scan `AGENTS.md`, handoff, and recent session context |
| `--agent-context TEXT` | Add CLI-only project/agent context |
| `--status` | Print Caveman/CBM readiness and exit |
| `--install-agent-stack` | Run the discovered agent-stack installer with confirmation |
| `--require-agent-stack` | Fail when the required agent stack cannot be configured |
| `--self-check` | Run built-in prompt-label checks without Ollama |
| `--help`, `-h` | Show current command help |

Use `--backend none` only when you intentionally want wrapped passthrough content. Because no model runs, non-English input is not translated.

### Troubleshooting

| Problem | Action |
| --- | --- |
| Refine is disabled | Install/configure Ollama or add a cloud API through Cloud Settings |
| Ollama waits a long time for the first token | Warm the model with `ollama run MODEL`, use a smaller model, or choose a cloud target in the UI |
| Cancel appears slow | Wait briefly while the active network response/socket closes; the output is cleared immediately |
| Cloud target is inactive | Check model, base URL, API-key environment name, and API key |
| Wrong content appears under LOG | Put only diagnostics in Evidence/`--log`; keep the actual request in Goal/Problem |
| No LOG section appears | Evidence/`--log` was empty; this is expected |
| Agent stack reports missing | Use **Install / fix** or run the packaged installer for your OS |

---

## Tiếng Việt

### Công cụ này làm gì

Công cụ chuyển yêu cầu thô bằng tiếng Anh, tiếng Việt, tiếng Hàn hoặc nội dung trộn nhiều ngôn ngữ thành một bản mô tả ngắn gọn bằng tiếng Anh cho coding agent.

Các tiêu đề, giải thích, yêu cầu, ràng buộc, câu hỏi và chỉ dẫn do AI tạo ra luôn bằng tiếng Anh. Code, đường dẫn tệp, identifier và log chẩn đoán đã dán được giữ nguyên để không làm sai bằng chứng kỹ thuật.

Bạn có thể dùng một trong hai giao diện:

| Giao diện | Phù hợp nhất | Mô hình hỗ trợ |
| --- | --- | --- |
| UI desktop | Nhập liệu có hướng dẫn, cấu hình cloud, xem tiến trình, hủy, kiểm tra, sửa và sao chép | Ollama và dịch vụ cloud đã cấu hình |
| Dòng lệnh | Tự động hóa, script, stdin, tệp và quy trình local | Ollama hoặc passthrough |

Tinh chỉnh bằng cloud chỉ có trong UI desktop. Công cụ dòng lệnh dùng Ollama local và không gọi dịch vụ cloud.

### Mở UI desktop

Chạy các lệnh sau từ thư mục gốc của repository.

Windows PowerShell:

```powershell
.\RefinePromptGate.ps1
```

Linux:

```bash
bash ./RefinePromptGate.sh
```

macOS terminal:

```bash
bash ./RefinePromptGate.sh
```

Launcher macOS có thể mở từ Finder:

```bash
./RefinePromptGate.command
```

Chạy trực tiếp bằng Python:

```powershell
python .\refine_prompt_gate.py
```

```bash
python3 ./refine_prompt_gate.py
```

### Cài bộ công cụ agent tùy chọn

Các bộ cài đã nằm trong repository này; không cần script thiết lập từ dự án host.

```powershell
.\scripts\install_agent_stack.ps1
```

```bash
./scripts/install_agent_stack.sh       # Linux
./scripts/install_agent_stack.command  # macOS
```

Dùng `python scripts/install_agent_stack.py --dry-run` để kiểm tra dependency mà không cài đặt hoặc thay đổi máy.

Tùy chọn lọc khi mở UI:

```powershell
.\RefinePromptGate.ps1 -Backend ollama
.\RefinePromptGate.ps1 -Backend cloud
.\RefinePromptGate.ps1 -Model "qwen3-coder:30b"
.\RefinePromptGate.ps1 -Raw "Sửa lỗi đăng nhập"
```

Với launcher shell hoặc Python trực tiếp, dùng dạng `--backend cloud`, `--model MODEL` và `--raw TEXT`.

### Chọn ngôn ngữ UI

Tại **Ngôn ngữ giao diện** ở góc trên bên phải, chọn:

- `English`
- `Tiếng Việt`
- `한국어`

Đổi ngôn ngữ UI không xóa nội dung đã nhập và không đổi mô hình đã chọn. Prompt kết quả vẫn luôn bằng tiếng Anh.

### Cấu hình mô hình

Chọn một mục khả dụng trong **Lựa chọn**.

- **Ollama:** xem `LOCAL_OLLAMA_GUIDE.md`, khởi động Ollama và pull/cấu hình mô hình.
- **Cloud:** nhấn **Cài đặt cloud**, chọn nhà cung cấp, nhập dịch vụ/mô hình và API key, rồi nhấn **Lưu**.

Chỉ các mô hình thực sự đã cấu hình mới xuất hiện. Công cụ không thêm một mục cloud chung hoặc không xác định.

Nếu chưa có mô hình, UI hiển thị **Cài Ollama hoặc cấu hình API cloud** và vô hiệu hóa nút **Tinh chỉnh**.

Mục cấu hình và API key nhập trong Cài đặt cloud chỉ có hiệu lực cho phiên đang chạy. Thêm mô hình vào `.userconfig` nếu cần giữ lại sau khi khởi động lại. Không commit API key vào source control.

### Điền Nội dung yêu cầu

Điền các trường theo thứ tự:

1. **Mục tiêu:** Nêu chính xác kết quả AI phải tạo ra.
2. **Vấn đề:** Mô tả hành vi hiện tại, phần đang lỗi và những gì bạn đã quan sát.
3. **Bằng chứng:** Dán error, debug log, build output hoặc stack trace. Trường này không bắt buộc. Nội dung được giữ trong `LOG`/`ERROR`, không đưa vào `TASK`.
4. **Điều chỉnh:** Nếu prompt kết quả trước đó sai hoặc thiếu, nói chính xác cần thay đổi điều gì. Trường này không bắt buộc.

Ví dụ Mục tiêu tốt:

```text
Sửa luồng reconnect multiplayer để người chơi quay lại khôi phục fleet hiện có thay vì tạo fleet trùng.
```

Ví dụ Vấn đề tốt:

```text
Sau khi network timeout, reconnect tạo fleet thứ hai. Fleet ban đầu vẫn còn trên server.
```

Chỉ ghi các yêu cầu đã được xác định rõ. Nếu chưa biết platform, phạm vi, hành vi mong đợi hoặc tiêu chí chấp nhận, hãy để chúng ở trạng thái chưa biết thay vì đoán.

### Tinh chỉnh, kiểm tra và sửa lại

1. Chọn mô hình.
2. Giữ **Quét dự án (CBM)** bật khi cần ngữ cảnh dự án. Nếu CBM không khả dụng, quá trình vẫn tiếp tục. Ngữ cảnh từ `AGENTS.md`, handoff và session được quét tự động.
3. Nhấn **Tinh chỉnh** hoặc `Ctrl+Enter`.
4. Theo dõi **Tiến trình** và **Nhật ký**.
5. Nhấn **Hủy tinh chỉnh** nếu chạy quá lâu.
6. Kiểm tra và chỉnh sửa **Prompt tiếng Anh đã tinh chỉnh**.
7. Nhấn **Xác nhận -> Sao chép** hoặc `Ctrl+S`.
8. Dán kết quả vào coding agent.

Nếu kết quả chưa đúng, giữ nội dung hiện có, ghi yêu cầu rõ ràng vào **Điều chỉnh**, rồi nhấn **Tinh chỉnh** lần nữa.

Nếu backend lỗi hoặc chỉ trả lại nội dung gốc chưa dịch, UI để trống vùng kết quả thay vì hiển thị nội dung tiếng Việt/tiếng Hàn như một prompt đã tinh chỉnh.

### Dùng dòng lệnh

Điểm vào CLI là `refine_prompt.py`. Các ví dụ sau chạy từ thư mục gốc của repository.

Tinh chỉnh local cơ bản:

```powershell
python .\refine_prompt.py "Sửa lỗi spawn"
```

```bash
python3 ./refine_prompt.py "Sửa lỗi spawn"
```

Đọc prompt từ stdin:

```powershell
Get-Content .\prompt.txt -Raw | python .\refine_prompt.py
```

```bash
cat ./prompt.txt | python3 ./refine_prompt.py
```

Truyền log bằng `--log`. Tùy chọn này nhận nội dung text, không nhận đường dẫn tệp:

```powershell
python .\refine_prompt.py "Sửa lỗi spawn" `
  --log (Get-Content .\error.txt -Raw)
```

```bash
python3 ./refine_prompt.py "Sửa lỗi spawn" \
  --log "$(cat ./error.txt)"
```

Thêm ngữ cảnh dự án và quét CBM:

```powershell
python .\refine_prompt.py "Sửa lỗi fleet reconnect" `
  --include-agent-context `
  --scan-cbm `
  --log (Get-Content .\server.log -Raw)
```

Chọn mô hình Ollama:

```powershell
python .\refine_prompt.py --model "qwen3-coder:30b" "Refactor quá trình tải fleet"
```

Ghi stdout vào tệp:

```powershell
python .\refine_prompt.py "Sửa quá trình tải fleet" |
  Set-Content .\refined_prompt.txt -Encoding utf8
```

```bash
python3 ./refine_prompt.py "Sửa quá trình tải fleet" > refined_prompt.txt
```

### Tùy chọn CLI

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `--model MODEL`, `-m MODEL` | Tên mô hình Ollama |
| `--backend ollama` | Tinh chỉnh bằng Ollama local; đây là mặc định |
| `--backend none` | Chế độ passthrough/debug; không chạy model, không đảm bảo kết quả tiếng Anh |
| `--log TEXT` | Nội dung chẩn đoán riêng; dùng cú pháp đọc tệp của shell nếu log nằm trong tệp |
| `--scan-cbm` | Thêm kết quả quét dự án CBM theo kiểu fail-soft |
| `--include-agent-context` | Quét `AGENTS.md`, handoff và ngữ cảnh session gần đây |
| `--agent-context TEXT` | Thêm ngữ cảnh project/agent chỉ dành cho CLI |
| `--status` | In trạng thái Caveman/CBM rồi thoát |
| `--install-agent-stack` | Chạy installer agent stack tìm được sau khi xác nhận |
| `--require-agent-stack` | Báo lỗi nếu không thể cấu hình agent stack yêu cầu |
| `--self-check` | Chạy kiểm tra nhãn prompt mà không cần Ollama |
| `--help`, `-h` | Hiển thị trợ giúp hiện tại |

Chỉ dùng `--backend none` khi bạn cố ý muốn nội dung passthrough. Vì không chạy model, nội dung không phải tiếng Anh sẽ không được dịch.

### Xử lý sự cố

| Vấn đề | Cách xử lý |
| --- | --- |
| Nút Tinh chỉnh bị vô hiệu hóa | Cài/cấu hình Ollama hoặc thêm API cloud bằng Cài đặt cloud |
| Ollama chờ token đầu tiên quá lâu | Chạy trước `ollama run MODEL`, dùng mô hình nhỏ hơn hoặc chọn cloud trong UI |
| Hủy chưa kết thúc ngay | Chờ một chút để đóng network response/socket; vùng kết quả được xóa ngay |
| Mô hình cloud không hoạt động | Kiểm tra model, base URL, tên biến môi trường API key và API key |
| Nội dung sai nằm trong LOG | Chỉ đặt thông tin chẩn đoán ở Bằng chứng/`--log`; đặt yêu cầu thật ở Mục tiêu/Vấn đề |
| Không có phần LOG | Bằng chứng/`--log` đang trống; đây là hành vi đúng |
| Agent stack báo thiếu | Dùng **Cài đặt / sửa** hoặc chạy bộ cài đi kèm cho hệ điều hành của bạn |

---

## 한국어

### 이 도구의 역할

이 도구는 영어, 베트남어, 한국어 또는 여러 언어가 섞인 원본 요청을 코딩 에이전트용의 간결한 영어 작업 지시문으로 변환합니다.

AI가 생성하는 제목, 설명, 요구 사항, 제약, 질문 및 지시는 영어로만 출력됩니다. 코드, 파일 경로, 식별자 및 붙여넣은 진단 로그는 기술적 증거가 손상되지 않도록 원문 그대로 유지됩니다.

두 가지 인터페이스를 사용할 수 있습니다.

| 인터페이스 | 적합한 용도 | 사용 가능한 대상 |
| --- | --- | --- |
| 데스크톱 UI | 안내식 입력, 클라우드 설정, 진행 상황, 취소, 검토, 수정 및 클립보드 복사 | Ollama 및 설정된 클라우드 서비스 |
| 명령줄 | 자동화, 스크립트, stdin, 파일 및 로컬 워크플로 | Ollama 또는 passthrough |

클라우드 정제는 데스크톱 UI에서 사용할 수 있습니다. 명령줄 정제기는 로컬 Ollama를 사용하며 클라우드 서비스를 호출하지 않습니다.

### 데스크톱 UI 시작

repository 루트에서 다음 명령을 실행하세요.

Windows PowerShell:

```powershell
.\RefinePromptGate.ps1
```

Linux:

```bash
bash ./RefinePromptGate.sh
```

macOS 터미널:

```bash
bash ./RefinePromptGate.sh
```

macOS Finder/더블클릭 실행 파일:

```bash
./RefinePromptGate.command
```

Python으로 직접 실행:

```powershell
python .\refine_prompt_gate.py
```

```bash
python3 ./refine_prompt_gate.py
```

### 선택적 에이전트 스택 설치

필요한 설치 프로그램은 이 repository에 포함되어 있으므로 host 프로젝트의 설정 스크립트가 필요하지 않습니다.

```powershell
.\scripts\install_agent_stack.ps1
```

```bash
./scripts/install_agent_stack.sh       # Linux
./scripts/install_agent_stack.command  # macOS
```

아무것도 설치하거나 변경하지 않고 dependency를 확인하려면 `python scripts/install_agent_stack.py --dry-run`을 사용하세요.

UI 실행 필터 예시:

```powershell
.\RefinePromptGate.ps1 -Backend ollama
.\RefinePromptGate.ps1 -Backend cloud
.\RefinePromptGate.ps1 -Model "qwen3-coder:30b"
.\RefinePromptGate.ps1 -Raw "로그인 오류 수정"
```

셸 실행 파일이나 Python 직접 실행에서는 `--backend cloud`, `--model MODEL`, `--raw TEXT` 형식을 사용하세요.

### UI 언어 선택

오른쪽 위의 **UI 언어**에서 다음 중 하나를 선택하세요.

- `English`
- `Tiếng Việt`
- `한국어`

UI 언어를 변경해도 입력한 텍스트가 지워지거나 선택한 모델이 바뀌지 않습니다. UI 언어와 관계없이 정제된 작업 지시문은 영어로 출력됩니다.

### 대상 설정

**선택**에서 사용 가능한 항목을 선택하세요.

- **Ollama:** `LOCAL_OLLAMA_GUIDE.md`를 참고하여 Ollama를 시작하고 모델을 pull/설정하세요.
- **클라우드:** **클라우드 설정**을 누르고 제공자, 서비스/모델 정보 및 API key를 입력한 뒤 **저장**을 누르세요.

실제로 설정된 대상만 표시됩니다. 일반적이거나 지정되지 않은 클라우드 항목은 추가되지 않습니다.

사용 가능한 대상이 없으면 UI에 **Ollama를 설치하거나 클라우드 API를 설정하세요**가 표시되고 **정제** 버튼이 비활성화됩니다.

클라우드 설정에서 추가한 대상과 API key는 실행 중인 세션에서만 사용할 수 있습니다. 재시작 후에도 유지하려면 대상을 `.userconfig`에 추가하세요. API key를 소스 제어에 커밋하지 마세요.

### 요청 작성 입력

다음 순서로 입력하세요.

1. **목표:** AI가 제공해야 하는 정확한 결과를 적으세요.
2. **문제:** 현재 동작, 고장 난 부분 및 이미 관찰한 내용을 설명하세요.
3. **증거:** 오류, 디버그 로그, 빌드 출력 또는 스택 트레이스를 붙여넣으세요. 선택 사항입니다. 이 내용은 `TASK`가 아닌 `LOG`/`ERROR`에 유지됩니다.
4. **수정:** 이전 정제 결과가 잘못되었거나 불완전했다면 무엇을 바꿔야 하는지 정확히 적으세요. 선택 사항입니다.

좋은 목표 예시:

```text
멀티플레이어 재접속 시 중복 fleet을 생성하지 않고 기존 fleet을 복원하도록 수정한다.
```

좋은 문제 설명 예시:

```text
네트워크 timeout 후 재접속하면 두 번째 fleet이 생성된다. 원래 fleet은 서버에 남아 있다.
```

확정된 요구 사항만 적으세요. 플랫폼, 범위, 기대 동작 또는 승인 기준을 모르면 추측하지 말고 미정 상태로 두세요.

### 정제, 검토 및 재수정

1. 대상을 선택하세요.
2. 프로젝트 컨텍스트가 필요하면 **프로젝트 스캔 (CBM)**을 켜 두세요. CBM을 사용할 수 없어도 작업은 계속됩니다. `AGENTS.md`, handoff 및 session 컨텍스트는 자동으로 스캔됩니다.
3. **정제**를 누르거나 `Ctrl+Enter`를 누르세요.
4. **진행 상황**과 **로그**를 확인하세요.
5. 너무 오래 걸리면 **정제 취소**를 누르세요.
6. **정제된 영어 프롬프트**를 검토하고 필요하면 편집하세요.
7. **확인 -> 클립보드 복사**를 누르거나 `Ctrl+S`를 누르세요.
8. 결과를 코딩 에이전트에 붙여넣으세요.

결과가 올바르지 않으면 기존 입력을 유지하고 **수정**에 정확한 변경 요청을 추가한 뒤 다시 **정제**를 누르세요.

백엔드가 실패하거나 번역되지 않은 원본 입력만 반환하면 UI는 해당 텍스트를 정제 결과로 표시하지 않고 결과 영역을 비워 둡니다.

### 명령줄 사용

CLI 진입점은 `refine_prompt.py`입니다. 다음 예시는 repository 루트에서 실행합니다.

기본 로컬 정제:

```powershell
python .\refine_prompt.py "spawn 오류 수정"
```

```bash
python3 ./refine_prompt.py "spawn 오류 수정"
```

stdin에서 프롬프트 읽기:

```powershell
Get-Content .\prompt.txt -Raw | python .\refine_prompt.py
```

```bash
cat ./prompt.txt | python3 ./refine_prompt.py
```

`--log`로 진단 텍스트를 전달하세요. 이 옵션은 파일 경로가 아닌 텍스트를 받습니다.

```powershell
python .\refine_prompt.py "spawn 오류 수정" `
  --log (Get-Content .\error.txt -Raw)
```

```bash
python3 ./refine_prompt.py "spawn 오류 수정" \
  --log "$(cat ./error.txt)"
```

프로젝트 컨텍스트와 CBM 스캔 추가:

```powershell
python .\refine_prompt.py "fleet 재접속 오류 수정" `
  --include-agent-context `
  --scan-cbm `
  --log (Get-Content .\server.log -Raw)
```

Ollama 모델 선택:

```powershell
python .\refine_prompt.py --model "qwen3-coder:30b" "fleet 로딩 리팩터링"
```

stdout을 파일로 저장:

```powershell
python .\refine_prompt.py "fleet 로딩 수정" |
  Set-Content .\refined_prompt.txt -Encoding utf8
```

```bash
python3 ./refine_prompt.py "fleet 로딩 수정" > refined_prompt.txt
```

### CLI 옵션

| 옵션 | 의미 |
| --- | --- |
| `--model MODEL`, `-m MODEL` | Ollama 모델 이름 |
| `--backend ollama` | 로컬 Ollama 모델로 정제; 기본값 |
| `--backend none` | passthrough/debug 모드; 모델 번역 및 영어 출력 보장 없음 |
| `--log TEXT` | 별도 진단 덤프; 파일의 경우 셸 파일 읽기 문법 사용 |
| `--scan-cbm` | 실패해도 계속되는 CBM 프로젝트 스캔 추가 |
| `--include-agent-context` | `AGENTS.md`, handoff 및 최근 session 컨텍스트 스캔 |
| `--agent-context TEXT` | CLI 전용 project/agent 컨텍스트 추가 |
| `--status` | Caveman/CBM 준비 상태를 출력하고 종료 |
| `--install-agent-stack` | 확인 후 발견된 agent-stack installer 실행 |
| `--require-agent-stack` | 필요한 agent stack을 설정할 수 없으면 실패 처리 |
| `--self-check` | Ollama 없이 내장 프롬프트 라벨 검사 실행 |
| `--help`, `-h` | 현재 명령 도움말 표시 |

`--backend none`은 의도적으로 passthrough가 필요할 때만 사용하세요. 모델이 실행되지 않으므로 영어가 아닌 입력은 번역되지 않습니다.

### 문제 해결

| 문제 | 해결 방법 |
| --- | --- |
| 정제 버튼이 비활성화됨 | Ollama를 설치/설정하거나 클라우드 설정에서 클라우드 API 추가 |
| Ollama의 첫 토큰 대기가 너무 김 | `ollama run MODEL`로 모델을 미리 로드하거나 더 작은 모델 또는 UI의 클라우드 대상 사용 |
| 취소가 즉시 끝나지 않음 | 활성 network response/socket이 닫힐 때까지 잠시 기다리세요. 결과 영역은 즉시 지워집니다 |
| 클라우드 대상이 비활성 상태 | model, base URL, API-key 환경 변수 이름 및 API key 확인 |
| 잘못된 내용이 LOG에 있음 | 증거/`--log`에는 진단 정보만 넣고 실제 요청은 목표/문제에 입력 |
| LOG 섹션이 없음 | 증거/`--log`가 비어 있으면 정상 동작입니다 |
| Agent stack 누락 표시 | **설치 / 복구**를 사용하거나 운영체제용 설치 프로그램을 실행하세요 |

