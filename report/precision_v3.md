# Precision bộ dò 3.0.0 theo mẫu ứng viên (av2_val)

> **Chưa đủ điều kiện R23a.** Người dùng đã chốt cả 87 dòng mà hai lượt gán khác nhau. 480 dòng còn lại chỉ có AI gán nhãn, và nhãn chưa được ghi vào bảng `Label`.

Detector `av2-rule-detector` 3.0.0: cut-in phát hiện theo đường đi thực tế (`docs/rules.md` R43); logic hard braking và pedestrian crossing không đổi. Gán nhãn ngày 2026-11-29 trên Argoverse 2 Motion Forecasting, split val.

## Kết quả

| Loại | Dòng mẫu | TP | FP | `?` (bỏ ra) | Precision | CI95 (Wilson) |
|---|---:|---:|---:|---:|---|---|
| `cut_in` | 200 | 97 | 102 | 1 | 0,487 | [0,419; 0,556] |
| `hard_braking` | 167 | 149 | 16 | 2 | 0,903 | [0,848; 0,939] |
| `pedestrian_crossing` | 200 | 181 | 12 | 7 | 0,938 | [0,894; 0,964] |

Precision = TP / (TP + FP). Nếu tính mọi dòng `?` là FP hoặc là TP, precision nằm trong khoảng: `cut_in` 0,485 đến 0,490; `hard_braking` 0,892 đến 0,904; `pedestrian_crossing` 0,905 đến 0,940.

Các dòng còn `?`: V3C007; V3H026, 058; V3P031, 044, 143, 151, 155, 179, 182.

Tách theo `near_edge`:

| Loại | `near_edge` | TP + FP | `?` | Precision | CI95 |
|---|---|---:|---:|---|---|
| `cut_in` | không | 111 | 1 | 0,495 | [0,404; 0,587] |
| `cut_in` | có | 88 | 0 | 0,477 | [0,376; 0,580] |
| `pedestrian_crossing` | không | 42 | 4 | 0,881 | [0,750; 0,948] |
| `pedestrian_crossing` | có | 151 | 3 | 0,954 | [0,907; 0,977] |

Mẫu `hard_braking` không có dòng nào `near_edge`.

**Recall: chưa đo.** Mẫu chỉ gồm ứng viên detector đã đề xuất, nên không biết detector bỏ sót bao nhiêu (R23a). Báo cáo này chỉ đo precision.

## Cách đo

1. **Nguồn:** 6 000 scene AV2 val ngẫu nhiên (`random.seed(42)` lấy 3 000 scene, `random.Random(43)` lấy thêm 3 000 scene khác).
2. **Mẫu:** `hard_braking` lấy hết 167 ứng viên. `pedestrian_crossing` lấy ngẫu nhiên 200 trong 3 011. `cut_in` có 200 ứng viên; tài liệu bàn giao không ghi tổng số ứng viên và cách chọn. Mẫu này thay file 106 ứng viên (3 000 scene đầu) đã commit trước đó; mã dòng được đánh lại, và chỉ 95/106 ứng viên cũ có trong mẫu mới (so theo scene, track và thời gian).
3. **Hướng dẫn:** `report/labels/labeling_guide_v3.md`. Hai lượt gán xem mỗi ứng viên trên một hình quỹ đạo kèm đồ thị tốc độ.
4. **Lượt 1:**
   - `cut_in`: một agent AI trong Antigravity (không ghi mô hình) gán 110 dòng đang giữ nhãn của nó. Claude Sonnet gán 80 dòng còn trống và gán lại 10 dòng `?`, tổng 90 dòng.
   - `hard_braking`, `pedestrian_crossing`: Claude Sonnet.
5. **Lượt 2:** ba subagent Claude Opus, mỗi loại một subagent, gán lại toàn bộ 567 dòng. Chúng được giao danh sách mã, hướng dẫn và hình, và được dặn không mở file nhãn lượt 1. Việc này dựa vào chỉ dẫn và báo cáo của chúng, không có chặn kỹ thuật. Với một số ca cut-in, Opus dùng thêm hình của ca khác cùng scene.
6. **Xem lại:** Claude Sonnet (người gán chính của lượt 1) xem lại 87 dòng lệch. Dòng nào hình không đủ để nói lượt 1 sai thì giữ nhãn lượt 1. Nhãn đổi có ghi chú bắt đầu bằng `[R]`. Các dòng hai lượt giống nhau không được xem lại ở bước này.
7. **Người dùng chốt:** hai quy tắc, rồi toàn bộ 87 dòng lệch (mục dưới). Nhãn người dùng đổi có ghi chú bắt đầu bằng `[U]`.
8. **Tính:** đếm trực tiếp cột `human_label` trong ba file `av2_val_*_v3_sample.csv`; CI95 dùng `wilson()` trong `pipeline_core/evaluation.py`. Nhãn **chưa** được chuyển sang bảng `Label` và chưa ghép theo R23.

## Mức đồng ý giữa hai lượt AI

Tính trên ba nhãn TP, FP, `?`.

| Loại | Giống nhau | Tỉ lệ | Cohen kappa | Số dòng đổi nhãn ở bước xem lại |
|---|---:|---:|---:|---:|
| `cut_in` | 145/200 | 0,725 | 0,51 | 12 |
| `hard_braking` | 154/167 | 0,922 | 0,69 | 4 |
| `pedestrian_crossing` | 181/200 | 0,905 | 0,44 | 1 |

Đây là mức đồng ý giữa các mô hình AI, không phải giữa người với người. Với `cut_in`, tỉ lệ giống nhau là 68/90 trên dòng Claude Sonnet gán và 77/110 trên dòng Antigravity gán.

Các dòng đổi nhãn ở bước xem lại:

- **`cut_in`:** V3C015, 026, 032, 034, 035, 036, 045, 064, 066, 118 từ TP sang FP; V3C111 từ FP sang TP; V3C052 từ FP sang `?`.
  - Cả 12 dòng đều do Antigravity gán ở lượt 1.
  - Ở 10 dòng TP sang FP, xe bị chen mới là xe đổi làn, còn vạch làn nghiêng hoặc cong trong hình. Chín dòng đã được kiểm bằng cách nắn cho vạch làn nằm ngang; V3C066 trên đường cong dựa vào so với giữa làn.
  - Ở V3C111 và V3C052, lý do "quá xa" của lượt 1 không đúng theo hướng dẫn đã làm rõ.
- **`hard_braking`:** V3H034, 064 từ `?` sang TP; V3H041 từ TP sang FP; V3H165 từ `?` sang FP.
- **`pedestrian_crossing`:** V3P108 từ `?` sang TP.

## Quy tắc người dùng chốt (2026-11-29)

### Hard braking sát ngưỡng: giữ TP

V3H010, 054, 100, 101, 118, 136, 143, 147: gia tốc xuống khoảng −3,1 đến −3,35 m/s², thời gian dưới −3 ước lượng bằng mắt khoảng 0,35 đến 0,5 s. Nhãn không đổi. Để so sánh: nếu tính cả 8 dòng là FP, precision là 141/165 = 0,855 [0,793; 0,900].

### Cut-in: chia theo hướng xe chen khoảng 2–4 s trước lúc vào

| Xe chen trước lúc vào | Nhãn |
|---|---|
| Cùng chiều, lệch hướng nhỏ (≲ 30°): làn kề, làn nhập, đường dẫn | TP nếu đủ bốn ý trong hướng dẫn |
| Từ đường ngang, đường nhánh vuông góc, hoặc ngược chiều rồi rẽ vào trước xe bị chen (lệch ≳ 45°) | FP |
| Hai xe từ hai hướng cùng rẽ vào một đường, xe bị chen rẽ vào sau | FP |

Quy tắc chưa nói rõ khoảng 30° đến 45°. Quy tắc đã được bổ sung vào `labeling_guide_v3.md` sau khi hai lượt gán đã xong, nên cả hai lượt gán khi chưa có quy tắc này.

**Cách áp dụng:** lọc cả 200 dòng cut-in bằng `heading` trong log AV2. Góc đo là chênh lệch giữa hướng trung bình của xe chen ở 2–4 s trước lúc vào và 1–3 s sau lúc vào. Thời điểm vào suy từ cửa sổ event; chỉ lấy mẫu có tốc độ trên 1 m/s; track ngắn thì lấy các mẫu sớm nhất. Bước lọc giữ cả những dòng có góc trên 25° khi so với hướng xe bị chen, hoặc so với các mẫu sớm nhất. Claude Sonnet xem lại hình rồi quyết.

- **5 dòng hai lượt khác nhau, vẫn FP:** V3C047 (97°), 073 (86°), 104 (62°), 135 (67°), 139. V3C139 chỉ đo được 26° vì log mới bắt đầu, nhưng thuộc dòng thứ ba của bảng, như V3C047 và V3C135.
- **3 dòng TP sang FP:** V3C120 (72°), V3C134 (78°), V3C192. Cả hai lượt gán trước đều ghi TP. V3C192 đo được 41° (47° nếu so với các mẫu sớm nhất) vì log bắt đầu khi xe đang rẽ; quyết định dựa vào hình, cho thấy xe đi ra từ đường nhánh. Nếu tính V3C192 là TP, `cut_in` là 98/199 = 0,492 [0,424; 0,561]. Người dùng chốt quy tắc, chưa xác nhận riêng ba dòng này.
- **Không đổi theo quy tắc:** V3C106 (29°, đường không có vạch làn) và V3C163 (30°, vào từ bên phải). Sau đó người dùng chốt V3C106 là FP vì lý do khác (nhiễu track).

**Giới hạn của bước lọc:** không phát hiện được ca mà track bắt đầu sau khi xe đã rẽ xong.

## Người dùng chốt 87 dòng lệch

Ngày 2026-11-29 người dùng gửi kết quả: nêu riêng 16 dòng cần đổi nhãn kèm lý do, và đồng ý với các dòng còn lại trong ba nhóm được giao kiểm. Cùng 13 dòng đã chốt theo hai quy tắc, cả 87 dòng đã có nhãn ở cột `nhan_nguoi_chot` của `report/labels/av2_val_v3_disagreements.csv`. 71/87 dòng giữ nhãn của bước xem lại.

| Loại | Dòng đổi |
|---|---|
| `cut_in` | V3C052, 076 từ `?` sang TP; V3C067 từ FP sang TP; V3C106, 152 từ TP sang FP; V3C007 từ FP sang `?` |
| `hard_braking` | V3H165 từ FP sang TP; V3H037 từ `?` sang TP |
| `pedestrian_crossing` | V3P021, 029, 033, 080, 154 từ TP sang FP; V3P031 từ TP sang `?`; V3P119 từ `?` sang TP; V3P025 từ `?` sang FP |

- **Số đo trong lý do:** nhiều lý do dẫn số đo từ bản đồ hoặc log (mã làn, thời điểm đổi làn, tỉ lệ thời gian người đi bộ ở trên đường, góc lệch) và gia tốc của detector. Ghi chú `[U]` chép lại các số này; Claude **chưa** tính lại.
- **V3P025:** người dùng cho biết người này băng qua ngoài vạch ở 0–7 s, còn cửa sổ sự kiện là 7,6–9,2 s, và giao cho Claude quyết. Claude ghi FP: R23 yêu cầu thời gian của nhãn và sự kiện phải chồng nhau (IoU ≥ 0,5), mà hai khoảng này không chồng nhau.
- **V3H165** nằm ngoài khoảng của quy tắc sát ngưỡng ghi ở trên (đáy −3,05 trên ô trung bình 1 s, rất ngắn). Người dùng chốt TP, dẫn số đo −3,47 m/s² của detector.

## Độ nhạy

| Cách tính | `cut_in` | `hard_braking` | `pedestrian_crossing` |
|---|---|---|---|
| Chỉ lượt 1 | 0,543 [0,473; 0,610] | 0,907 [0,852; 0,943] | 0,969 [0,933; 0,986] |
| Chỉ lượt 2 (Opus) | 0,571 [0,497; 0,642] | 0,848 [0,786; 0,895] | 0,932 [0,888; 0,960] |
| Chỉ dòng hai lượt giống nhau | 0,579 [0,498; 0,657] | 0,901 [0,844; 0,939] | 0,972 [0,937; 0,988] |
| Sau bước xem lại của AI | 0,500 [0,431; 0,569] | 0,896 [0,840; 0,934] | 0,969 [0,934; 0,986] |
| **Sau khi người dùng chốt (bảng Kết quả)** | **0,487 [0,419; 0,556]** | **0,903 [0,848; 0,939]** | **0,938 [0,894; 0,964]** |

Bốn cách tính đầu **chưa** áp quy tắc cut-in và chưa có quyết định của người dùng. Dòng "chỉ lượt 2" của `cut_in` bỏ ra 25 dòng `?`. Dòng "hai lượt giống nhau" bỏ các ca khó, nên không đại diện cho cả mẫu.

## Giới hạn

- **480 dòng chưa có người xác nhận.** Đó là các dòng hai lượt AI giống nhau, gồm cả 3 dòng đổi theo quy tắc cut-in. Nhiều mô hình AI đọc cùng một hình có thể sai giống nhau. V3H026, 058 và V3P143 còn `?` trong nhóm này.
- **Tiêu chí không đồng đều.** Khi chốt dòng lệch, lý do dùng thêm bản đồ và log, ví dụ người đi bộ có thật sự ở trên phần đường xe chạy trong cửa sổ hay không. Hai lượt AI chỉ dựa vào hình, và tiêu chí này **chưa** áp cho 480 dòng còn lại. Theo tiêu chí đó, 5 dòng `pedestrian_crossing` lệch đã đổi từ TP sang FP, nên số của loại này có thể còn giảm nếu áp cho cả mẫu. Việc xác định xe nào đổi làn theo mã làn cũng có thể làm đổi nhãn `cut_in`.
- **Bước xem lại của AI không độc lập** với lượt 1, vì cùng một mô hình thực hiện. Điều này chỉ còn ảnh hưởng ở những dòng người dùng đồng ý theo nhãn của bước đó.
- **`cut_in` khó gán nhất.** Hình vẽ theo hướng của xe bị chen, nên vạch làn thường nghiêng và vạch rất mờ. Opus đánh dấu 106/200 dòng là ít chắc chắn. Lỗi do vạch nghiêng có thể còn ở các dòng hai lượt giống nhau.
- **`pedestrian_crossing`:** nhiều track ngắn hoặc chỉ có đoạn đầu, đoạn cuối của lần băng qua.
- **Mẫu không hoàn toàn độc lập.** `hard_braking` có 4 cặp cùng scene và cùng track (V3H016/017, 050/051, 059/060, 079/080). `cut_in` 200 dòng thuộc 168 scene, `pedestrian_crossing` 200 dòng thuộc 181 scene. CI Wilson coi các dòng là độc lập nên có thể hẹp hơn thực tế.
- **Không so trực tiếp với `precision_v2.md`** (cut-in 0,70): khác phiên bản detector, mẫu, hướng dẫn và người gán.
- Brief chưa đặt mục tiêu số cho precision, nên báo cáo không gắn nhãn đạt hay không đạt.
