# Hướng dẫn sử dụng bộ kiểm chứng Directional-MPC

Bộ file này chạy mã thực nghiệm gốc tại commit cố định, lưu bằng chứng thực thi và đối chiếu kết quả bằng bộ kiểm tra bảng dữ liệu viết riêng. Workflow đã được tích hợp vào repository. Kết quả chạy cục bộ trước khi tích hợp được lưu tại [hồ sơ thực thi ngày 14/12/2026](evidence/2026-12-14-local/README.md). Trạng thái của các lần chạy CI được xem riêng trên [GitHub Actions](https://github.com/kimphuctran/directional-mpc/actions/workflows/directional-mpc-verification.yml).

Commit được khoá là `54c729d5955649dbc0014e24250f5b7a1696f9b4`. Chương trình kiểm tra commit, Git tree và SHA-256 của từng file, rồi tạo bản sao thực nghiệm mới từ `git archive`. Dữ liệu sinh ra nằm trong thư mục kết quả riêng; checkout nguồn không bị dùng làm nơi ghi kết quả.

## 1. Chuẩn bị và kiểm thử nhanh

Cần Linux, Bash, Git, GCC và Python 3.12. Chạy từ thư mục gốc repository này, với checkout nguồn thực nghiệm riêng:

```bash
export PYTHONDONTWRITEBYTECODE=1
git clone https://github.com/kimphuctran/directional-mpc.git ../directional-mpc-source
git -C ../directional-mpc-source checkout --detach 54c729d5955649dbc0014e24250f5b7a1696f9b4
python3 -m unittest discover -s verify/tests -p test_harness.py -v
python3 verify/run.py --source ../directional-mpc-source --out ../dmcp-quick --mode quick --timeout-seconds 300
```

Chế độ này không cần cài NumPy hoặc SciPy. Lệnh wrapper tương đương là:

```bash
bash verify.sh quick ../directional-mpc-source ../dmcp-quick 300
```

Chọn một trong hai cách chạy, vì thư mục `--out` phải mới hoặc rỗng. Kết quả cũ không bị ghi đè. Quick kiểm tra nguồn, bộ điều khiển thực thi và bảy tình huống C của smoke test; quick đạt không có nghĩa toàn bộ bài báo đã tái lập.

## 2. Chạy đầy đủ thực nghiệm số

Chuẩn bị CPython 3.12.16 và chọn GCC 14 làm lệnh `gcc` trên `PATH`. Workflow tự cấu hình các thành phần này. Khi chạy tại máy cá nhân:

```bash
python3.12 -c 'import sys; assert sys.version_info[:3] == (3, 12, 16), sys.version'
python3.12 -m venv ../dmcp-venv
source ../dmcp-venv/bin/activate
python -m pip install --require-hashes --only-binary=:all: -r verify/requirements-linux-py312.lock
python -m pip check
gcc --version
python -m unittest discover -s verify/tests -v
python verify/run.py --source ../directional-mpc-source --out ../dmcp-full --mode full --timeout-seconds 18000
```

Wrapper thay thế: `bash verify.sh full ../directional-mpc-source ../dmcp-full 18000`. Không dùng Python `-O`, `-OO` hoặc tắt assertions. Giữ nguyên cờ biên dịch của nguồn.

Full chạy pipeline `study`, audit, kiểm tra hình, checker gốc và checker độc lập. Các phép đo native chạy tuần tự. File lock khoá phiên bản và SHA-256 của wheel cho Linux x86-64, CPython 3.12; runner đối chiếu thêm sáu dependency gốc. `constraints.txt` chỉ là phương án khoá phiên bản cho môi trường khác, cần xác nhận riêng. Sai khác CPU, BLAS hoặc GCC có thể ảnh hưởng các trường hợp sát biên và thời gian đo; không tự nới ngưỡng.

Để thêm phần RTL, dùng thư mục kết quả mới:

```bash
python -m pip install -c verify/constraints.txt -r ../directional-mpc-source/rtl/requirements.txt
python verify/run.py --source ../directional-mpc-source --out ../dmcp-full-hardware --mode full-hardware --timeout-seconds 18000
```

Các gói RTL được khoá phiên bản riêng, chưa nằm trong wheel lock của phần số. Phạm vi này có mô phỏng, tổng hợp và định tuyến; không nạp bo mạch hoặc đo công suất.

## 3. Phân biệt kỳ vọng với kết quả đã quan sát

| Nội dung | Vị trí |
| --- | --- |
| Các giá trị kỳ vọng, như 288.000 lượt tham chiếu và 26.585 quyết định sớm | `verify/expected_criteria.json` |
| Trạng thái thực tế, bước đã chạy, mã thoát | `run.json` trong thư mục kết quả |
| Đối chiếu từng tiêu chí, giá trị kỳ vọng và quan sát | `independent-check.json`, nếu bước này đã chạy |
| Log và cấu hình môi trường | `logs/`, `provenance/` |
| Bảng dữ liệu mới sinh | `source/results/` |
| Sáu PDF dự kiến | `source/article/`: `bisector`, `rate`, `learning`, `time`, `paths`, `blocking` |

`not_run`, lỗi, hết thời gian hoặc bị ngắt không được tính là đạt. Phần số và phần hardware có trạng thái riêng. Kiểm tra PDF xác nhận tên, chữ ký định dạng và file không rỗng, không đánh giá chất lượng hình. Chi tiết tiêu chí nằm trong [bản rà soát checker](CRITERIA_AUDIT.md).

## 4. Đóng gói bằng chứng và kiểm tra checksum

Có thể đóng gói cả lần chạy thất bại để điều tra. Không sửa dữ liệu đã được lập checksum:

```bash
python3 verify/integrity.py check ../dmcp-full
python3 verify/archive_run.py --run-dir ../dmcp-full --output-dir ../dmcp-export --label full
(cd ../dmcp-export && sha256sum -c directional-mpc-full.tar.gz.sha256)
mkdir ../dmcp-unpacked
tar -xzf ../dmcp-export/directional-mpc-full.tar.gz -C ../dmcp-unpacked
python3 verify/integrity.py check ../dmcp-unpacked/directional-mpc-full
```

Bản xuất giữ kết quả, hình, binary, log và provenance; không chép lại các file nguồn upstream đã được Git theo dõi. `run/EXPORT.json` ghi repository, commit và phần đã lược bỏ; `source.lock.json` giữ hash nguồn. Giấy phép DAQP được giữ riêng trong `provenance/third-party-licenses/DAQP_LICENSE.txt` nếu có. Thư mục chạy gốc không bị sửa.

`provenance/original-full-run.SHA256SUMS` là danh mục lịch sử trước khi lược nguồn, không dùng để kiểm bản xuất rút gọn. `run/SHA256SUMS` mới kiểm các file thực sự xuất. Checksum từng file, checksum tar và GitHub `artifact-digest` có phạm vi khác nhau; tính toàn vẹn không thay thế kết luận số học.

## 5. Dùng workflow

Workflow nằm tại `.github/workflows/directional-mpc-verification.yml` trong repository này. Quick chạy khi push hoặc mở PR. Tại **Actions → Directional-MPC independent verification → Run workflow**, chọn `full` hoặc `full-hardware`. Full bắt đầu sau khi quick đạt. Bộ điều phối dùng revision của sự kiện CI; nguồn nghiên cứu được checkout riêng tại commit 12/12 đã cố định. Thay đổi mã nghiên cứu trên `master` không tự thay đổi snapshot được kiểm chứng. Các lệnh cục bộ trong tài liệu này chạy từ thư mục gốc repository; luôn giữ checkout nguồn riêng ở commit đã nêu.

Workflow lưu log kể cả khi lỗi thông thường, yêu cầu giữ artifact 30 ngày và ghi checksum. Tải bằng chứng trước khi hết hạn. Mất runner hoặc huỷ cứng có thể ngăn upload; [tài liệu workflow](workflow-design.md) giải thích các giới hạn này.

Tính độc lập nằm ở quy trình kiểm chứng, hợp đồng dữ liệu và bộ đối chiếu bảng viết riêng. Thuật toán điều khiển, solver và audit số học vẫn dùng mã gốc; gói không phải chứng minh thuật toán độc lập hoặc chứng nhận an toàn toàn hệ thống. Các thông báo bản quyền của nguồn được giữ nguyên.
