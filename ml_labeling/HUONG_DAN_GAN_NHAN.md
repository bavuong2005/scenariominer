# Hướng dẫn gán nhãn

Mục tiêu: có nhãn để train một model nhận ra 5 loại tình huống. Định nghĩa từng loại ở [DINH_NGHIA_TINH_HUONG.md](DINH_NGHIA_TINH_HUONG.md), **đọc trước khi làm**.

## Dữ liệu

Tập val của AV2 Motion có 24 988 log, chia theo thứ tự tên:

| Phần | Số log | Dùng để |
|---|---:|---|
| 1, 2, 3, 4 | 5 000 mỗi phần | Gán nhãn, train và test |
| 5 | 4 988 | Demo, không gán nhãn |

Không ai phải xem hết 20 000 log. Máy đã lọc sẵn **4 203 ca** đáng xem, mỗi ca là một tình huống nghi ngờ trong một log:

| Loại | Phần 1 | Phần 2 | Phần 3 | Phần 4 | Tổng |
|---|---:|---:|---:|---:|---:|
| Cut-in (`cut_in`) | 539 | 502 | 479 | 497 | 2 017 |
| Người đi bộ (`pedestrian_crossing`) | 319 | 330 | 314 | 329 | 1 292 |
| Phanh gấp (`hard_braking`) | 158 | 164 | 125 | 155 | 602 |
| Cut-out (`cut_out`) | 55 | 52 | 48 | 49 | 204 |
| Xe ngược chiều lấn làn (`oncoming_intrusion`) | 18 | 27 | 22 | 21 | 88 |
| **Tổng** | **1 089** | **1 075** | **988** | **1 051** | **4 203** |

Danh sách này có cả ca detector 4.4.0 báo lẫn ca chỉ gần giống, nên **nhiều ca sai là bình thường**. Bạn không cần tải bộ dữ liệu AV2.

## Việc cần làm bây giờ: bước 2

| Bước | Ai làm | Làm gì | Ghi vào |
|---|---|---|---|
| 1. Đã xong | Agent của thành viên *k* | Gán cả 5 loại của **phần k** | `labels/agent/part_k.csv` |
| **2. Làm ngay** | Thành viên | Duyệt các ca được phân công, trên cả 4 phần | `labels/human/` |

**Phân công bước 2** (cách làm ở [Bước 2](#bước-2-thành-viên-duyệt-trên-trang-html)):

| Thành viên | Chọn mục này trên trang | Số ca | File nhãn |
|---|---|---:|---|
| **Hưng** | Cut-in (1500 ca đầu) | 1 500 | `labels/human/cut_in_1.csv` |
| **An** | Người đi bộ | 1 292 | `labels/human/pedestrian_crossing.csv` |
| **Vương** | Phanh gấp | 602 | `labels/human/hard_braking.csv` |
| **Vanh** | Cut-out | 204 | `labels/human/cut_out.csv` |
| | Lấn làn | 88 | `labels/human/oncoming_intrusion.csv` |
| | Cut-in (517 ca cuối) | 517 | `labels/human/cut_in_2.csv` |

Cut-in có hai người duyệt nên **Hưng và Vanh cần thống nhất cách hiểu trước**, nhất là ca vào cách khoảng 2 giây.

Phân công bước 1 (đã xong):

| Thành viên | Phần (*k*) | File của bước 1 |
|---|:---:|---|
| **An** | 1 | `labels/agent/part_1.csv` |
| **Vương** | 2 | `labels/agent/part_2.csv` |
| **Hưng** | 3 | `labels/agent/part_3.csv` |
| **Vanh** | 4 | `labels/agent/part_4.csv` |

Mỗi file chỉ một người ghi nên không bị conflict. Cả nhóm làm chung nhánh `ml-detector`.

Chỉ file trong `labels/human/` được dùng để train. Nhãn của agent là gợi ý.

---

## Bước 1: agent gán nhãn

Thành viên mở agent trong thư mục repo và gửi câu sau, thay `K` bằng số phần của mình (An 1, Vương 2, Hưng 3):

> Bạn là người gán nhãn phần **K**. Đọc `ml_labeling/DINH_NGHIA_TINH_HUONG.md` và mục "Quy định cho agent" trong `ml_labeling/HUONG_DAN_GAN_NHAN.md`, rồi gán nhãn mọi ca trong `ml_labeling/cases/cards/part_K/`. Ghi vào `ml_labeling/labels/agent/part_K.csv`. Xong thì chạy `python ml_labeling/scripts/check_labels.py agent K` và sửa tới khi không còn lỗi.

Mỗi phần có khoảng 1 000 ca trong hơn 50 file thẻ, agent có thể phải chạy nhiều phiên. Nếu bị ngắt, gửi lại đúng câu trên: agent làm tiếp từ ca chưa có nhãn.

Sau đó push:

```bash
git pull --rebase
git add ml_labeling/labels/agent/part_K.csv
git commit -m "Agent labels part K"
git push
```

**Đến đây là xong phần của bạn lúc này.**

### Quy định cho agent

**Đọc gì.** Đọc các thẻ trong `cases/cards/part_K/`. Mỗi file có tối đa 20 ca, mỗi ca là một bảng số liệu theo thời gian lấy từ log gốc. Không cần mở log AV2 hay hình.

**Cách đọc thẻ:**

- Nghĩa các cột ghi ở đầu mỗi file.
- Bảng gồm cả log. Dòng có `*` là khoảng nên xem trước, nhưng tình huống xảy ra ở lúc khác vẫn tính là đúng, miễn đúng loại và đúng vai. Tốc độ tính bằng m/s.
- Dấu `-` là không có dữ liệu.
- Lệch ngang: dương là bên trái, âm là bên phải.
- Làn được đặt tên A, B, C... riêng cho từng ca. "A nối thẳng sang B" nghĩa là đi từ A sang B **không** phải đổi làn. "A kề bên trái B" thì đi từ A sang B **là** đổi làn.
- Dịch ngang so với làn: xe nào có số này đổi nhiều là xe đó đang đổi làn. Làn cong không làm số này đổi.

**Ghi gì.** File CSV, UTF-8, dòng đầu đúng như mẫu:

```csv
case_id,label,reason
CI-0000b0f9-1,dung,"Xe chen đổi từ làn A sang làn B, vào trước xe bị chen 9 m và ở lại."
HB-0000b0f9-1,sai,"Phanh mạnh nhưng xe sau cách hơn 6 giây."
```

- `label` chỉ nhận `dung`, `sai`, `khong_ro`.
- `reason` bắt buộc: một câu tiếng Việt ngắn, nêu điều quyết định. Đặt trong dấu ngoặc kép.

**Cách làm:**

1. Làm lần lượt từng file thẻ. Đọc xong một file thì ghi ngay nhãn của file đó vào CSV, để bị ngắt giữa chừng vẫn làm tiếp được từ ca chưa có nhãn.
2. Tự đọc và suy xét từng ca. **Không viết script hay đặt ngưỡng để gán hàng loạt**: làm vậy chỉ chép lại luật cũ, model không học thêm được gì.
3. **Không mở** `cases/provenance.csv` (cho biết ca nào detector đã báo) và file nhãn của phần khác.
4. Chỉ ghi vào file `part_K.csv` của mình. Không sửa file nào khác, trừ khi được yêu cầu.

---

## Tổng hợp sau bước 1 (trưởng nhóm)

```bash
git pull
python ml_labeling/scripts/check_labels.py summary
```

Lệnh in số ca đúng, sai, không rõ của từng loại theo từng phần, để chia việc cho bước 2. Nếu tỉ lệ đúng của một phần lệch hẳn các phần khác, có thể agent phần đó hiểu định nghĩa khác.

---

## Bước 2: thành viên duyệt trên trang HTML

Xem mình duyệt loại nào ở [bảng phân công](#việc-cần-làm-bây-giờ-bước-2).

```bash
git pull
python ml_labeling/label.py
```

Trình duyệt tự mở `http://127.0.0.1:8700`. Chỉ cần Python, không phải cài thêm gì. Chọn mục của bạn ở góc trên bên trái.

| Phím | Tác dụng |
|---|---|
| `1` | Đúng, sang ca tiếp theo |
| `2` | Sai, sang ca tiếp theo |
| `3` | Không rõ, sang ca tiếp theo |
| `←` `→` | Ca trước, ca sau |
| `0` | Xóa nhãn của ca này |
| `Space` | Dừng hoặc phát |
| `↑` `↓` | Nhanh hơn, chậm hơn |
| `F` | Đưa khung nhìn về ban đầu (lăn chuột để phóng to, kéo để di chuyển) |

- **Màu:** đỏ là xe hoặc người gây ra tình huống, xanh là xe bị ảnh hưởng, cam là xe cản (cut-out), xám là xe khác, chấm tím là người đi bộ khác. Vạch trắng trên thân là đầu xe.
- **Viền cam** quanh khung hình: khoảng nên chú ý. Tình huống xảy ra ở lúc khác trong log vẫn tính là đúng.
- **Gợi ý của agent** ở thanh dưới. Hãy tự xem rồi quyết, đừng bấm theo agent.
- **Nhãn tự lưu** sau mỗi lần bấm. Tắt đi mở lại thì làm tiếp từ ca chưa duyệt. Nếu hiện chữ đỏ "CHƯA LƯU ĐƯỢC" thì chạy lại `label.py`.

Xong thì kiểm tra và push, thay `cut_in_1` bằng tên file nhãn của bạn trong bảng phân công. Có thể push giữa chừng để không mất nhãn:

```bash
python ml_labeling/scripts/check_labels.py human cut_in_1
git pull --rebase
git add ml_labeling/labels/human/cut_in_1.csv
git commit -m "Human labels cut_in_1"
git push
```

---

## Sau khi có đủ nhãn: train

1. `python ml_labeling/scripts/pack_for_colab.py` tạo file `ml_labeling/train/train_data.zip`.
2. Mở [train/train.ipynb](train/train.ipynb) trên Colab, chạy từ trên xuống, tải file zip lên khi được hỏi.

Train và test chia sẵn theo log (80/20, cột `split` trong `cases/cases.csv`). Notebook bỏ qua ca `khong_ro`, đánh trọng số lớp, rồi train và so sánh hai cách trên tập test:

| Cách | Ai tìm ca | Ai quyết định |
|---|---|---|
| 1. Luật | Luật 4.4.0 | Luật 4.4.0 |
| 3. Luật nới lỏng + ML | Luật nới ngưỡng | Model |
