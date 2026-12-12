# Xe ngược chiều lấn làn, phần 4, lô 2

Nghĩa các cột:

- `t`: t (s)
- `v_lan`: v xe lấn
- `lan`: xe lấn đang ở
- `sau`: tâm xe lấn cách làn đúng chiều (m)
- `v_doidien`: v xe đối diện
- `truoc`: xe đối diện phía trước (m)
- `lech`: xe đối diện lệch ngang (m)
- `goc`: lệch hướng (độ)
- `gap_sau`: gặp nhau sau (s)

## OI-ca9add4e-1

Khoảng nên xem trước 1.5–3.8 s (dòng có dấu *). xe lấn làn: vehicle; xe đối diện: vehicle.

```
t,v_lan,lan,sau,v_doidien,truoc,lech,goc,gap_sau
0.0,0.6,khác,0.0,6.7,-77.4,5.3,2,-
0.5,1.2,khác,18.9,6.3,-49.6,-55.5,54,-
1.0,1.9,khác,0.3,5.8,62.6,-9.3,175,8.1
1.5*,2.6,làn ngược chiều,0.5,5.4,58.9,-4.2,179,7.4
2.0*,3.3,làn ngược chiều,0.7,4.8,54.2,-8.3,175,6.7
2.5*,4.2,làn ngược chiều,1.0,4.1,50.2,-6.7,176,6.1
3.0*,5.0,làn ngược chiều,1.4,3.3,46.2,-4.8,177,5.5
3.5*,5.5,làn ngược chiều,1.4,2.9,41.5,10.2,166,5.0
4.0,5.4,khác,0.9,2.4,35.1,18.0,156,4.6
4.5,5.3,khác,3.8,1.8,33.7,10.0,167,4.8
5.0,6.5,khác,6.3,1.2,31.0,-1.9,174,4.0
5.5,6.6,khác,3.2,1.1,27.2,-2.1,174,3.6
6.0,6.0,khác,0.3,1.0,23.8,2.3,178,3.4
6.5,5.5,làn đúng chiều,0.0,0.8,20.3,4.7,173,3.2
7.0,4.9,làn đúng chiều,0.0,0.8,17.2,5.4,172,3.0
8.0,3.8,làn đúng chiều,0.0,0.9,12.3,4.9,173,2.7
9.0,3.9,làn đúng chiều,0.0,1.0,7.6,4.2,176,1.6
10.0,3.1,làn đúng chiều,0.0,0.9,3.5,4.0,178,0.9
```
