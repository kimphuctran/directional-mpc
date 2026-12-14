> Historical preparation report. This report describes the completed local run before GitHub integration. Its statements about the repository not being modified and GitHub Actions not having run refer to that earlier preparation stage. For current usage, see [the integrated guide](../../README.md); for current CI status, use the Actions page. The full data archive was delivered separately and is identified by its checksum in this folder.

# Báo cáo bàn giao — kiểm chứng tái lập độc lập Directional-MPC

Ngày lập: 2026-12-14T09:12:28+01:00 (Europe/Paris).

## 1. Kết quả và phạm vi

Bộ file cung cấp workflow GitHub Actions, trình chạy cô lập, bộ kiểm tra kết quả viết riêng, nhật ký thực thi và các lớp SHA-256. Mã nghiên cứu được cố định tại commit [`54c729d5955649dbc0014e24250f5b7a1696f9b4`](https://github.com/kimphuctran/directional-mpc/commit/54c729d5955649dbc0014e24250f5b7a1696f9b4), ghi ngày 12/12/2026 lúc 20:47:42 UTC, tương ứng 21:47:42 tại Pháp. Gói kiểm tra commit, Git tree và SHA-256 của 73 file nguồn trước khi chạy.

Repository gốc không bị chỉnh sửa, không có commit, push, pull request hay workflow dispatch được gửi lên GitHub. Bộ chạy lấy một snapshot mới bằng `git archive` và sinh dữ liệu bên trong snapshot đó.

| Hạng mục | Kết quả thực tế của lần chuẩn bị gói |
| --- | --- |
| Đối chiếu commit và 73 file nguồn | Đã thực hiện |
| Kiểm thử nhanh từ `reproduce.sh smoke` | `pass` — bảy trường hợp vô hướng |
| Kiểm thử bộ kiểm chứng | `39` bài thử đạt; fixture tổng hợp và thử lỗi có chủ đích |
| Workflow YAML, các lệnh Bash và action pins | `pass`; 14 khối Bash, 8 lần dùng action đã cố định SHA |
| Toàn bộ lượt chạy số tại máy chuẩn bị | `pass` |
| Phạm vi kết quả số | `pass` |
| Bộ kiểm tra độc lập | `pass`; {'pass': 99, 'fail': 0} |
| Mô phỏng/tổng hợp/định tuyến phần cứng | `not_run` trong lần bàn giao này |
| Chạy workflow trên dịch vụ GitHub Actions | `not_run` |

Kết quả của kiểm thử fixture không được dùng thay cho kết quả khoa học. Các giá trị kỳ vọng được giữ trong `verify/expected_criteria.json`; các quan sát chỉ được đọc từ dữ liệu thực nghiệm và ghi trong `independent-check.json`. Không điền số kỳ vọng vào ô quan sát khi file thiếu hoặc bước chưa chạy.

## 2. Bằng chứng thực thi nghiên cứu số

Thời điểm bắt đầu UTC: `2026-12-14T07:05:59.925097+00:00`. Thời điểm kết thúc UTC: `2026-12-14T08:09:29.796566+00:00`. Thời lượng toàn bộ lượt chạy: `3809.871451` giây, bao gồm các bước kiểm tra và xử lý kết quả.

| Bước | Trạng thái | Exit code | Thời lượng giây, nếu đo |
| --- | --- | --- | --- |
| `source` | pass | 0 | — |
| `environment` | pass | 0 | — |
| `smoke` | pass | 0 | 9.343078 |
| `study` | pass | 0 | 3583.437744 |
| `audit` | pass | 0 | 199.244991 |
| `figures` | pass | 0 | — |
| `hardware` | not_run | None | — |
| `original_check` | pass | 0 | 4.678914 |
| `independent_check` | pass | 0 | 5.26989 |
| `source_unchanged` | pass | 0 | — |

Lưu ý: nội dung thực sự được chạy của wrapper và checker được lưu trong thư mục provenance của lượt chạy. Nhật ký, source lock, môi trường và các file kết quả được lưu cùng checksum. Các bản sửa của bộ kiểm chứng trong quá trình chuẩn bị có kiểm thử riêng; không có sửa đổi nào đối với mã nghiên cứu được cố định. Archive xuất kết quả giữ dữ liệu, biểu đồ và binary được sinh ra; các file nguồn đã có trên GitHub được xác định bằng commit và source lock thay vì được chép lại. `EXPORT.json` giải thích sự khác nhau giữa inventory của lượt chạy ban đầu và inventory của archive xuất ra.

### Các tiêu chí trọng yếu: kỳ vọng và quan sát

| Tiêu chí | Kỳ vọng | Quan sát đọc từ kết quả | Trạng thái |
| --- | --- | --- | --- |
| Lượt tham chiếu interval | 288000 | 288000 | pass |
| Quyết định sớm, mọi bit depth | 26585 | 26585 | pass |
| Quyết định sớm, bits < 8 | `{"air": 14541, "pair": 3689, "road": 3597}` | `{"air": 14541, "pair": 3689, "road": 3597}` | pass |
| Tham chiếu pass0 | 288000 | 288000 | pass |
| Nhóm quyết định có giải thích | 2860 | 2860 | pass |
| Slew: passed theo phương pháp | `{"full_cd": 20574, "full_drop": 20372, "full_shared": 8980, "optim_gap": 7852}` | `{"full_cd": 20574, "full_drop": 20372, "full_shared": 8980, "optim_gap": 7852}` | pass |
| Slew: full_cd, nonkkt | 20141 | 20141 | pass |
| Slew: full_cd, plan_far | 16270 | 16270 | pass |
| Tie chính xác: mã tham chiếu | 64 | 64 | pass |
| Tham chiếu horizon dài | 1536 | 1536 | pass |
| Block: số truy vấn chính | 6144 | 6144 | pass |
| Block: sai khác của raw chưa kiểm chứng | 5 | 5 | pass |
| Block: raw sai nhưng được chấp nhận | 0 | 0 | pass |
| Block: chấp nhận theo N | `{"128": 1860, "32": 1521, "64": 1737}` | `{"128": 1860, "32": 1521, "64": 1737}` | pass |
| Block: reference margin dương | 6144 | 6144 | pass |
| Block: lift margin dương | 5118 | 5118 | pass |
| Matched: chấp nhận với ràng buộc hoạt động | `{"128": 30, "32": 35, "64": 32}` | `{"128": 30, "32": 35, "64": 32}` | pass |
| Roadset: max abs(error) | `{"strictly_less_than": 0.125}` | 0.124992046562142 | pass |
| Roadset: max abs(proxy) | `{"strictly_less_than": 1.403}` | 1.4024924024195895 | pass |
| Low-friction circle: departures | 3 | 3 | pass |

Các tiêu chí còn lại, bao gồm phiên `blocks_repeat`, tính đúng đắn của native/repeat/matched, giải thích biên, governor, followup và các kiểm tra cấu trúc, có đầy đủ trong báo cáo JSON của lượt chạy. Bản kiểm kê toàn bộ điều kiện gốc có trong `docs/CRITERIA_AUDIT.md`.

### Nếu có kiểm tra chưa đạt

Không có tiêu chí thất bại trong báo cáo kiểm tra độc lập đã tạo.

Các bước thất bại ở mức wrapper hoặc chương trình gốc được giữ trong `run.json`: `[]`. Không sửa số đếm, seed hay tolerance để biến một lượt chạy thất bại thành đạt.

## 3. Những điểm cần hiểu đúng trong `src/check.py`

1. **288.000 là số lượt tham chiếu.** Quần thể này được tạo bởi 3 loại mô hình × 5 bit depth × 2 seed × 80 episode × 120 thời điểm. Đây là dữ liệu mô phỏng theo episode; các thời điểm trong cùng quỹ đạo có phụ thuộc. Số quyết định sớm kỳ vọng là 26.585. Trong phạm vi chính bits < 8, tổng kỳ vọng là 21.827, gồm road 3.597, air 14.541 và pair 3.689.

2. **Hai kiểm tra biên có cả tolerance tương đối.** Mã gốc dùng `np.allclose(..., atol=1e-10)` và giữ mặc định `rtol=1e-5`. Bộ kiểm tra riêng giữ nguyên cả hai giá trị; không coi đây là sai số tuyệt đối thuần túy 1e-10. Công thức so sánh theo [NumPy 2.3](https://numpy.org/doc/2.3/reference/generated/numpy.allclose.html) là `abs(a-b) <= atol + rtol*abs(b)`.

3. **`freeze.json` kiểm tra tính toàn vẹn nội bộ.** Manifest được tạo sau khi fit; nó không phải bộ hash mô hình chuẩn được công bố độc lập. Bộ kiểm tra mới còn yêu cầu chính xác ba khóa road, air, pair và từ chối manifest rỗng.

4. **Không loại mọi ô trống.** Trong `block_check.csv`, lift để trống biểu thị từ chối chứng nhận. Kiểm tra mới nối từng trường hợp với bảng block để xác nhận ô trống đúng với quyết định từ chối, còn trường hợp được chấp nhận có lift hữu hạn và dương. Với RTL, 171 ca bổ sung không có reference theo thiết kế.

5. **Số đếm theo nhóm phải gắn với nhãn.** Các giá trị của horizon được đối chiếu trực tiếp với N = 32, 64, 128; followup được đối chiếu với cặp tag/budget. Nhờ vậy, đổi nhãn nhưng giữ thứ tự tổng không được xem là đạt.

6. **Phần cứng có trạng thái riêng.** Mã gốc có thể thông báo numerical passed trong khi hardware skipped. Chế độ hardware gốc còn kết thúc trước `src/check.py`; wrapper có bước kiểm tra sau phần cứng. Các mục 687 ca RTL, 275 accept trong 516 ca đầu, 290 chu kỳ và fmax > 10 MHz chỉ là điều kiện kỳ vọng khi chưa chạy phần cứng.

7. **Timing không có ngưỡng pass trong checker gốc.** Các trung vị được in ra để mô tả máy chạy. Không dùng kết quả trong môi trường chuẩn bị chung này để kết luận speedup, latency hoặc worst-case execution time có thể chuyển sang mọi máy khác.

## 4. Thiết kế workflow và artifacts

Workflow có ba lựa chọn: `quick`, `full` và `full-hardware`. Quick chạy khi push hoặc pull request trong repository kiểm chứng. Hai chế độ dài được khởi động thủ công; full job chỉ chạy sau khi quick đạt.

Mỗi job checkout riêng bộ kiểm chứng và repository nghiên cứu. Checkout nghiên cứu cố định SHA đầy đủ; quyền token chỉ có `contents: read`, không giữ credentials trong checkout. Các action checkout, setup-python và upload-artifact cũng được cố định bằng commit SHA đã đối chiếu với repository chính thức.

Môi trường CI dùng Ubuntu 24.04, CPython 3.12.16 và GCC 14. Job dài tạo virtual environment mới, cài 16 dependency của nghiên cứu số bằng wheel-hash lock cho Linux x86_64/CPython 3.12 và bật `--require-hashes --only-binary=:all:`. RTL có file version pin riêng của nguồn. Cấu hình BLAS một luồng, assertion Python và compiler flags gốc được giữ.

Khi lỗi thông thường xảy ra, workflow vẫn thu nhật ký, báo cáo, dữ liệu có sẵn và artifacts. Có timeout nội bộ ngắn hơn timeout job, để chừa thời gian dừng tiến trình và xuất bằng chứng. Dừng cứng toàn bộ runner vẫn có thể làm bước upload không chạy. Artifact được đặt tên theo run ID/attempt và yêu cầu lưu 30 ngày; chính sách repository có thể giới hạn thời gian này theo [tài liệu GitHub](https://docs.github.com/en/actions/tutorials/store-and-share-data).

Có ba lớp checksum khác nhau: SHA-256 từng file trong `SHA256SUMS`; SHA-256 của archive `.tar.gz`; và `artifact-digest` của gói vận chuyển trên GitHub. Hash xác nhận tính toàn vẹn của byte được lưu. Nó không thay thế kiểm tra nội dung khoa học; timestamp, nén và timing có thể làm hash khác nhau giữa các lượt chạy hợp lệ.

## 5. Môi trường và giới hạn của bằng chứng hiện có

Môi trường quan sát: `Linux-6.18.64-x86_64-with-glibc2.41`; Python `3.12.16 (main, Oct 26 2026, 14:08:45) [Clang 23.1.3 ]`; GCC `gcc (Debian 14.2.0-19) 14.2.0`. Các phiên bản dependency khoa học quan sát: `{"numpy": "2.3.5", "scipy": "1.17.0", "pandas": "2.2.3", "matplotlib": "3.10.8", "python-flint": "0.9.0", "daqp": "0.12.0"}`.

Lượt chạy cục bộ sử dụng virtual environment có quyền truy cập các package đã có của runtime, với sáu version gốc được kiểm tra chính xác. Việc resolve lock và dry-run chế độ hash của cả 16 package đã thành công; điều đó không phải bằng chứng rằng lượt chạy cục bộ bắt đầu từ một cài đặt sạch bằng wheel lock. Workflow đã chuẩn bị bước cài đặt sạch để áp dụng cho lần chạy CI tiếp theo.

Đây là kiểm chứng độc lập về điều phối, kiểm tra file, đối chiếu bảng và ghi bằng chứng. Các thuật toán điều khiển, solver và audit số học vẫn là mã của commit nguồn. Kết quả không tạo thành một implementation solver thứ hai, một chứng minh toán học mới, hay chứng nhận an toàn toàn hệ thống trên phương tiện thực.

## 6. Sử dụng bộ file

`README.md` có các lệnh chạy đầy đủ; `HUONG_DAN_VI.md` có hướng dẫn tiếng Việt. Để dùng GitHub Actions, đưa nội dung gói, gồm cả thư mục ẩn `.github`, vào một repository kiểm chứng riêng và commit lên default branch. Sau đó chọn Actions → Directional-MPC independent verification → Run workflow → full hoặc full-hardware. [GitHub yêu cầu workflow_dispatch hiện diện trên default branch](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow).

Đọc `evidence/DELIVERY_STATUS.json` và các archive trong `evidence/` để kiểm tra các lần đã thực sự thực hiện. Dùng `python3 verify/integrity.py check <thư_mục>` để xác minh cả nội dung và danh sách file; file bị thêm, thiếu hoặc sửa đều được báo lỗi. Mỗi lần thực nghiệm phải dùng thư mục đầu ra mới.
