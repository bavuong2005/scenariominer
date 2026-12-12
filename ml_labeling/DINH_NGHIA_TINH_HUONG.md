# Thế nào là một tình huống đúng

Tài liệu này diễn đạt lại cách detector 4.4.0 nhận ra 5 loại tình huống, để mọi người và mọi agent gán nhãn theo cùng một chuẩn.

## Quy tắc chung

- **Mỗi ca chỉ hỏi một câu:** tình huống *thuộc loại này* có xảy ra giữa *đúng các đối tượng được tô màu* không? Có tình huống khác, hoặc xảy ra với xe khác, thì vẫn là **sai**.
- **Đúng vai:** xe hoặc người màu đỏ phải là bên gây ra tình huống, xe xanh phải là bên bị ảnh hưởng. Tình huống có thật nhưng hai bên đổi vai cho nhau thì là **sai**.
- **Không xét thời gian:** tình huống xảy ra ở bất kỳ lúc nào trong log cũng tính là **đúng**. Khoảng được đánh dấu (viền cam trên trang HTML, dấu `*` trong thẻ số liệu) chỉ gợi ý chỗ nên xem trước.
- **"Xe"** gồm ô tô, xe tải, xe buýt, xe máy. Không gồm xe đạp.
- **Xe bị ảnh hưởng là xe bất kỳ**, không cần là xe ghi log.
- **Phải có thật trong log.** Vị trí nhảy, tốc độ vọt lên rồi rơi vô lý, xe đỗ mà rung qua lại là nhiễu: chọn **sai**. 1–1,5 giây đầu và cuối log hay bị nhiễu nhất.
- **Không rõ** chỉ dùng khi xem kỹ vẫn không quyết được. Ca không rõ bị bỏ khi train.
- Các con số bên dưới là mốc ước lượng. Ca sát mốc thì nhìn vào ý nghĩa của tình huống để quyết, không cần đo từng chút.

---

## 1. Cut-in (chen ngang)

**Một xe đang ở bên cạnh đổi làn vào ngay trước mặt một xe khác đang chạy, rồi ở lại đó.**

Đúng khi có **đủ** các ý:

1. Lúc đầu xe chen ở ngoài đường đi của xe bị chen.
2. **Chính xe chen** rời làn của nó để sang. Xe bị chen giữ nguyên đường đi của mình.
3. Lúc vào, xe chen ở phía trước và khá gần: xe bị chen mất khoảng 2 giây trở xuống là tới đuôi xe chen.
4. Sau đó xe chen tiếp tục chạy phía trước, cùng hướng, ít nhất khoảng 1 giây.

Sai khi:

- **Xe bị chen mới là xe đổi làn**, ra nằm sau xe chen. Đây là kiểu nhầm hay gặp nhất.
- **Xe chen chỉ chạy theo làn của nó**: làn cong, hai làn nhập thành một, hoặc rẽ theo làn ở giao lộ. Nó có vào trước xe kia nhưng không đổi làn.
- Xe chen rẽ ra từ đường ngang hoặc đường nhánh.
- Xe chen chỉ cắt ngang qua, hoặc vào rồi ra ngay.
- Hai xe chạy song song ở hai làn kề.
- Xe chen vào ở quá xa phía trước.

## 2. Phanh gấp

**Một xe đang chạy phanh mạnh, và có xe phía sau bị ảnh hưởng.**

Đúng khi có **đủ** các ý:

1. Xe phanh đang chạy thật (khoảng 18 km/h trở lên) rồi giảm tốc mạnh hơn hẳn phanh thông thường (khoảng 3 m/s² trở lên), kéo dài ít nhất nửa giây.
2. Cả hai cách đo tốc độ (đo trực tiếp và tính từ vị trí) đều cho thấy giảm mạnh.
3. **Có xe đi theo sau, cùng làn, cùng hướng**, gần tới mức phải để ý: cách khoảng 3 giây trở xuống.

Sai khi:

- **Không có xe nào bị ảnh hưởng phía sau**: xe sau ở làn bên, ở quá xa, hoặc đứng yên.
- Chỉ giảm tốc nhẹ, từ từ.
- Chỉ một trong hai cách đo thấy giảm mạnh (nhiễu).

Phanh mạnh để dừng đèn đỏ hay nhường đường **vẫn đúng** nếu có xe sau bị ảnh hưởng.

## 3. Người đi bộ băng qua trước đầu xe

**Một người đi bộ băng ngang ngay trước đầu một xe đang tham gia giao thông.**

Đúng khi có **đủ** các ý:

1. Người đang đi bộ thật: không đứng yên, không chạy nhanh hay đạp xe.
2. Người đi **cắt ngang** hướng xe, không đi dọc theo.
3. Người có bước xuống lòng đường hoặc vạch qua đường, và vào **đúng đường xe sẽ đi**, ở phía trước đầu xe, trong khoảng 20 m trở lại.
4. Thuộc một trong hai kiểu:
   - **Xe đang tới:** xe đang chạy và sẽ tới chỗ người trong khoảng 3 giây.
   - **Xe nhường:** xe đã dừng hoặc đi chậm, người băng qua ngay trước đầu xe.

Sai khi:

- Người đi trên vỉa hè, hoặc chỉ đứng chờ ở mép đường.
- Người ở làn khác hoặc nhánh đường khác mà xe không đi qua. Xe rẽ thì xét theo đường nó **thật sự** rẽ.
- Người đã qua xong từ lâu trước khi xe tới, hoặc băng qua phía sau xe.
- Xe đỗ, suốt lúc đó không tham gia giao thông.

Không cần có vạch qua đường. Cả nhóm người cùng băng qua thì mỗi người là một ca, xét riêng.

## 4. Xe ngược chiều lấn làn

**Một xe chạy sang làn của chiều ngược lại và lao về phía một xe đang đi đúng chiều.**

Đúng khi có **đủ** các ý:

1. Xe lấn làn đang **chạy tới** (không lùi) trong làn ngược chiều ít nhất khoảng 1 giây, ở ngoài giao lộ.
2. Xe lấn hẳn sang, không phải chỉ đè vạch giữa hay cắt cua (tâm xe cách làn đúng chiều của nó khoảng 1 m trở lên).
3. Phía trước nó có xe đang chạy **đối đầu**, gần như cùng một vệt đường, hai xe sẽ gặp nhau trong khoảng 5 giây nếu không ai tránh.

Gồm cả xe lấn sang để vượt hay tránh xe đỗ, và xe đi ngược chiều hẳn.

Sai khi:

- Chỉ đè vạch hoặc cắt góc lúc rẽ.
- Không có xe nào đối đầu, hoặc xe kia đang đứng yên hay ở làn khác nên không gặp nhau.
- Hai xe đi ngược chiều bình thường, mỗi xe một làn.

## 5. Cut-out (tách ra)

**Xe chạy phía trước đổi làn tránh sang bên, làm lộ ra một xe chậm hoặc đứng yên ngay trước mặt xe theo sau.**

Có ba xe: xe tách ra (đỏ), xe theo sau (xanh), xe cản (cam). Đúng khi có **đủ** các ý:

1. Lúc đầu xe đỏ chạy trước xe xanh, cùng làn, ít nhất khoảng 1 giây.
2. Xe đỏ **đổi làn** tách hẳn ra. Xe đỏ rẽ ở giao lộ thì không tính.
3. Xe xanh **giữ làn** và đang chạy.
4. Ngay lúc xe đỏ tách ra, trước mặt xe xanh là xe cam đứng yên hoặc chậm hơn hẳn (khoảng một nửa tốc độ xe xanh trở xuống), xe xanh sẽ chạm nó trong khoảng 4 giây nếu không phanh.

Sai khi:

- Xe đỏ rẽ ở giao lộ, hoặc xe xanh cũng đổi làn theo.
- Xe cam ở làn khác, chạy nhanh gần bằng xe xanh, hoặc còn quá xa.
- Xe đỏ vốn ở làn bên từ đầu.
