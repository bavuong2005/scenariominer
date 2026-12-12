Đúng. Nếu ScenarioMiner chỉ **phát hiện Cut-in/Hard Braking/Pedestrian Crossing → xuất&#x20;**`.xosc`**&#x20;→ chạy esmini**, thì nhóm đang làm lại những gì thị trường đã có, thậm chí ở quy mô nhỏ hơn.

MathWorks đã phát hiện các sự kiện từ log và sinh biến thể; Foretellix đã phân tích coverage, KPI và sinh scenario có ràng buộc. Ngay cả nhóm P-056 cũng đã làm replay, validation và biến thể phanh.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://www.mathworks.com\&sz=32)

MATLAB & Simulink+3



Vậy mình nghĩ phải đổi câu hỏi từ **“Làm sao xuất được nhiều kịch bản?”** sang **“Những kịch bản sinh ra giúp kỹ sư kiểm thử được điều gì mà cách thông thường chưa làm tốt?”**

## **1. Ba hướng mình đánh giá đáng cân nhắc**

| Hướng cải tiến                                                 | Giá trị khác biệt                                                                                                         | Khả thi với nhóm                          |
| -------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------- |
| **A. Sinh kịch bản phản thực (Counterfactual Scenario Pairs)** | Sinh các cặp kịch bản gần giống nhau nhưng một trường hợp nguy hiểm, một trường hợp an toàn để kiểm thử ranh giới hành vi | **Cao**                                   |
| **B. Tự động tìm vùng tham số khó thay vì quét ngẫu nhiên**    | Tập trung tạo test case ở những vùng ít được dữ liệu thực bao phủ hoặc gần ranh giới nguy hiểm                            | Trung bình                                |
| **C. Scenario mining cho giao thông hỗn hợp Việt Nam**         | Phát hiện tình huống xe máy len lỏi, cắt ngang, tương tác không theo làn truyền thống                                     | Thấp hiện tại do thiếu trajectory phù hợp |

Cả ba đều có tiền lệ trong lĩnh vực kiểm thử xe tự hành. Vì vậy, đây là những **hướng tạo khác biệt có thể chứng minh trong phạm vi đồ án**, không phải khẳng định phát minh hoàn toàn mới trên thế giới.

## **2. Hướng mình chọn: Counterfactual Scenario Mining**

Đây là hướng sáng tạo nhưng vẫn tận dụng được pipeline nhóm đã có.

**Ví dụ Hard Braking:**

Từ một event phanh gấp thực trong AV2, thay vì chỉ tạo 100 biến thể vận tốc ngẫu nhiên, hệ thống tạo các cặp tình huống có kiểm soát:

Cùng một scene, chỉ thay đổi mức giảm tốc


# **Scenario A**

>−3,9 m/s²

    Không đạt ngưỡng Hard Braking giả định là −4,0 m/s²

>Negative

# **Scenario B**

>−4,1 m/s²

    Vượt ngưỡng Hard Braking trong cùng thời lượng yêu cầu

>Positive


Ngưỡng là giả định minh họa. Hai kịch bản phải đáp ứng cùng quy tắc thời lượng và các ràng buộc vật lý.

Cả hai được xuất thành `.xosc` và chạy esmini.

Với **Cut-in**, có thể tạo một cặp trong đó xe nhập làn phía trước ego và một cặp chỉ di chuyển gần làn nhưng không nhập vào. Với **Pedestrian Crossing**, một cặp người đi bộ cắt qua hành lang xe, cặp còn lại đi sát nhưng không cắt qua.

**Lợi ích thực tế:** Kỹ sư không chỉ có thêm kịch bản mà có các *bài kiểm tra đối chứng* để xem hệ thống có phân biệt đúng những thay đổi nhỏ nhưng quan trọng về hành vi hay không.

Tuy nhiên, phải nói rõ: nhóm chưa có ADAS stack thực sự để kiểm thử phản ứng lái xe. Trước mắt, các cặp này có thể đánh giá **detector và tính đúng đắn của scenario generation**. Chưa thể tuyên bố đã chứng minh độ an toàn của xe.

## **3. Nhóm có thực hiện được không?**

Mình đánh giá **khá khả thi**, vì có thể tái sử dụng phần lớn công việc đã làm:

- Detector tìm được event gốc.
- Parameter extractor đã có thông số tốc độ, gia tốc, khoảng cách.
- Generator `.xosc` và esmini đã có PoC.
- Chỉ cần thêm logic sinh **hai biến thể có kiểm soát** và kiểm chứng lại nhãn sự kiện từ kết quả mô phỏng.

Phần khó nhất không phải sinh hai file `.xosc`, mà là **đảm bảo sự khác nhau giữa chúng đúng về mặt ngữ nghĩa**, đặc biệt với Cut-in và Pedestrian Crossing.

Mình sẽ triển khai Hard Braking trước, rồi mới mở rộng.

Để chứng minh đây không chỉ là parameter sweep được đổi tên, nhóm cần đo:

1. **Valid Pair Rate:** Bao nhiêu cặp thỏa ràng buộc và chạy thành công?
2. **Label Flip Rate:** Bao nhiêu cặp thực sự tạo ra hai nhãn sự kiện khác nhau sau mô phỏng?
3. **Detector Robustness:** Detector có phân biệt đúng hai trường hợp gần ranh giới không?

Điểm thứ ba rất đáng giá. Nếu hệ thống phát hiện sai ở những trường hợp sát ngưỡng, nhóm đã tìm được những ca kiểm thử hữu ích, thay vì chỉ tạo số lượng scenario lớn.

## **4. Nhưng đây có đủ mới so với thị trường?**

**Không nên khẳng định ngay là đủ.** Foretellix đã có constrained-random generation và kiểm thử theo coverage; MathWorks cũng sinh biến thể có sự kiện va chạm.&#x20;



Đóng góp của nhóm nên được phát biểu hẹp và chính xác hơn:

> **ScenarioMiner tự động khai thác sự kiện giao thông thực để tạo các cặp kịch bản phản thực có thay đổi tối thiểu, giữ ràng buộc vật lý và kiểm chứng sự thay đổi ngữ nghĩa của sự kiện sau mô phỏng, qua đó phục vụ kiểm thử độ nhạy của detector.**

Muốn gọi đây là đóng góp nghiên cứu, nhóm vẫn cần khảo sát sâu các phương pháp *counterfactual scenario generation* và thiết kế baseline cùng ngân sách sinh kịch bản.

## **5. Mình sẽ ưu tiên thế nào?**

- **Trước 22/11:** Giữ nguyên MVP hiện có. Không thay kiến trúc; nếu đủ thời gian, tạo một cặp Hard Braking đối chứng để minh họa ý tưởng.
- **Sprint 2–3:** Phát triển Counterfactual Generator và bộ kiểm chứng event, đánh giá trên ba lớp nếu dữ liệu cho phép.
- **Sprint 4:** So sánh với parameter sweep thông thường bằng Valid Pair Rate, Label Flip Rate và khả năng phát hiện lỗi của detector.

Blender không cần thiết cho hướng này. Dữ liệu Việt Nam có thể là hướng mở rộng riêng, không phải điều kiện để bắt đầu.

**Chốt quan điểm:** Mình nghiêng về **Counterfactual Scenario Mining** hơn việc bổ sung LLM, Blender, vector search hay dashboard. Nó tác động trực tiếp vào giá trị của ScenarioMiner: *không chỉ chuyển log thành kịch bản, mà tự động tạo ra những phép thử có mục đích và có thể kiểm chứng*. Đây là một hướng khác biệt đủ cụ thể để nhóm mang đi trao đổi với mentor, và vẫn nằm trong khả năng thực hiện với PoC hiện tại.