# Benchmark bộ phát hiện: luật 4.4.0 và luật nới lỏng + ML

Ngày đo: 2026-12-11. So sánh hai cách phát hiện 5 loại tình huống trên cùng một tập test do người gán nhãn.

| Cách | Ai tìm ca nghi ngờ | Ai quyết định |
|---|---|---|
| **Cách 1**: Luật 4.4.0 | Luật 4.4.0 | Luật 4.4.0 |
| **Cách 3**: Luật nới lỏng + ML (được chọn) | Cùng bộ luật, ngưỡng nới lỏng | Model XGBoost |

## Kết quả

Cách 3 bắt được nhiều hơn hẳn (recall 0,53 → 0,89) mà precision không giảm (0,85 ở cả hai cách). F1 tăng từ **0,65** lên **0,87**.

| Loại | Cách | Precision | Recall | F1 | TP | FP | FN |
|---|---|---:|---:|---:|---:|---:|---:|
| Cut-in | 1 | 0,735 | 0,587 | 0,652 | 61 | 22 | 43 |
| | **3** | **0,757** | **0,779** | **0,768** | 81 | 26 | 23 |
| Phanh gấp | 1 | **0,931** | 0,458 | 0,614 | 27 | 2 | 32 |
| | **3** | 0,839 | **0,797** | **0,817** | 47 | 9 | 12 |
| Người đi bộ băng qua | 1 | **0,952** | 0,561 | 0,706 | 119 | 6 | 93 |
| | **3** | 0,942 | **1,000** | **0,970** | 212 | 13 | 0 |
| Xe ngược chiều lấn làn (*) | 1 | 0,333 | 0,125 | 0,182 | 1 | 2 | 7 |
| | **3** | **0,500** | **0,375** | **0,429** | 3 | 3 | 5 |
| Cut-out (*) | 1 | 0,333 | 0,133 | 0,190 | 2 | 4 | 13 |
| | **3** | **0,524** | **0,733** | **0,611** | 11 | 10 | 4 |
| **Cả 5 loại, gộp mọi ca** | 1 | **0,854** | 0,528 | 0,652 | 210 | 36 | 188 |
| | **3** | 0,853 | **0,889** | **0,871** | 354 | 61 | 44 |
| **Trung bình 5 loại** | 1 | 0,657 | 0,373 | 0,469 | | | |
| | **3** | **0,712** | **0,737** | **0,719** | | | |

(*) Chỉ có 8 ca lấn làn và 15 ca cut-out đúng trong tập test: quá ít để kết luận.

Dòng "gộp mọi ca" bị người đi bộ chi phối (212 trong 398 ca đúng). Dòng "trung bình 5 loại" coi năm loại quan trọng như nhau.

- **TP**: báo đúng. **FP**: báo nhầm. **FN**: bỏ sót.
- **Precision** = TP / (TP + FP): trong các ca báo ra, bao nhiêu ca đúng.
- **Recall** = TP / (TP + FN): trong các ca đúng, bắt được bao nhiêu.

### Khoảng tin cậy 95% (Wilson)

| Loại | Precision, cách 1 | Precision, cách 3 | Recall, cách 1 | Recall, cách 3 |
|---|---|---|---|---|
| Cut-in | 0,63–0,82 | 0,67–0,83 | 0,49–0,68 | 0,69–0,85 |
| Phanh gấp | 0,78–0,98 | 0,72–0,91 | 0,34–0,58 | 0,68–0,88 |
| Người đi bộ băng qua | 0,90–0,98 | 0,90–0,97 | 0,49–0,63 | 0,98–1,00 |
| Xe ngược chiều lấn làn | 0,06–0,79 | 0,19–0,81 | 0,02–0,47 | 0,14–0,69 |
| Cut-out | 0,10–0,70 | 0,32–0,72 | 0,04–0,38 | 0,48–0,89 |
| Cả 5 loại | 0,80–0,89 | 0,82–0,88 | 0,48–0,58 | 0,85–0,92 |

Với cut-in, phanh gấp và người đi bộ, recall của hai cách tách hẳn nhau, còn precision thì chồng lên nhau. Vì vậy có thể nói cách 3 bắt được nhiều hơn, nhưng chưa thể nói cách nào báo chính xác hơn.

## Cách đo

- **Dữ liệu**: Argoverse 2 Motion Forecasting, tập val, 20 000 log. Luật nới lỏng và luật 4.4.0 tìm được 4 203 ca nghi ngờ.
- **Nhãn**: người duyệt cả 4 203 ca, mỗi ca một người: 2 080 đúng, 2 007 sai, 116 không rõ (bỏ qua).
- **Chia tập**: theo log, 80% train và 20% test, không log nào nằm ở cả hai. Train 3 297 ca, test 790 ca (398 đúng, 392 sai).
- **Model**: XGBoost, một model cho cả 5 loại, 177 đặc trưng, lấy trung bình 3 lần train. Ngưỡng giữ ca chọn bằng kiểm chéo trên tập train, không dùng tập test.

## Giới hạn

- **Recall là tương đối.** Tình huống mà cả luật nới lỏng cũng bỏ sót thì không có trong tập test, nên recall thật thấp hơn số trên ở cả hai cách.
- **Mỗi ca chỉ một người gán nhãn**, và người gán thấy gợi ý của AI. Các số này chưa đạt yêu cầu hai người gán nhãn của R23a.
- **Chuẩn gán chưa đều.** Cut-in do hai người gán có tỉ lệ đúng 21% và 40%. 271 ca người đi bộ được đổi từ sai (theo AI) sang đúng, nên loại này gần như không còn ca sai để đo.

## Chạy lại

Mở [train.ipynb](../ml_labeling/train/train.ipynb) và chạy từ trên xuống; bảng ở mục 3. Nhãn nằm trong [ml_labeling/labels/human](../ml_labeling/labels/human/).

Chạy nguyên phần phát hiện của pipeline trên 544 log test cho kết quả gần như trùng: cách 1 có F1 0,650, cách 3 có F1 0,874.
