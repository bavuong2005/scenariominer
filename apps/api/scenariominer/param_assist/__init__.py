"""Gợi ý tham số bằng LLM cho cut-in, hard braking, người đi bộ (R45–R47; R48–R49 hoãn).

- `derived`: áp giá trị (R45), mô hình động học nhanh và giải ngược (R46); `cut_in`, `hard_braking`,
  `pedestrian` là mô hình theo loại, `kinematics` là phần chung.
- `tools`: ngữ cảnh an toàn và ba hàm chỉ đọc cho LLM; `llm`: vòng OpenAI function calling (R47).
- `cli`: chạy độc lập.

Package độc lập: chưa nối vào pipeline, API hay UI. Chỉ đọc các module `pipeline_core`,
không sửa chúng. Tích hợp vào lô Concrete Scenario sau khi phần sinh lô có trên main.
"""
