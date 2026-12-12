# Cut-in, phần 4, lô 21

Nghĩa các cột:

- `t`: t (s)
- `v_chen`: v xe chen
- `v_bichen`: v xe bị chen
- `truoc`: xe chen trước đầu xe bị chen (m)
- `lech`: lệch ngang khỏi đường đi xe bị chen (m)
- `goc`: lệch hướng (độ)
- `lan_chen`: làn xe chen
- `lan_bichen`: làn xe bị chen
- `ngang_chen`: xe chen dịch ngang so với làn (m)
- `ngang_bichen`: xe bị chen dịch ngang so với làn (m)

## CI-c3b8d1f2-1

Khoảng nên xem trước 6.5–9.5 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,19.4,15.5,10.4,-4.1,0,A,I,0.0,0.0
1.0,19.2,15.5,13.6,-4.0,0,B,J,0.1,0.0
2.0,19.2,15.5,17.8,-3.9,1,C,K,0.5,0.0
3.0,19.1,15.0,21.0,-3.8,0,D,L,0.5,0.1
3.5,19.0,14.8,23.6,-3.8,0,D,M,0.4,0.2
4.0,19.0,14.5,25.5,-3.8,0,E,M,0.5,0.1
4.5,19.0,14.6,26.8,-3.6,1,E,N,0.6,0.1
5.0,19.2,14.6,28.8,-3.3,1,E,N,0.9,0.1
5.5,19.2,14.6,31.1,-3.0,0,E,N,1.3,0.1
6.0,19.0,14.9,33.2,-2.6,0,E,O,1.6,0.1
6.5*,18.7,15.1,35.2,-2.3,0,E,O,2.0,0.0
7.0*,18.6,15.3,36.7,-2.0,0,E,O,2.3,0.0
7.5*,18.5,15.4,37.6,-1.9,0,F,O,2.5,0.0
8.0*,18.6,15.4,39.0,-1.7,0,F,O,2.6,0.0
8.5*,18.8,15.5,41.1,-1.5,0,G,O,2.8,0.1
9.0*,19.1,15.3,42.9,-1.3,0,H,O,3.0,0.1
9.5*,19.3,15.0,45.0,-1.1,0,H,O,3.2,0.1
10.0,19.4,14.2,47.5,-1.0,0,H,O,3.4,0.1
10.5,19.6,13.7,50.6,-0.8,0,H,G,3.6,0.1
```

Quan hệ làn: A nối thẳng sang B; J kề bên trái A; K kề bên trái B; B nằm trong giao lộ; C nối thẳng sang D; M kề bên trái C; D nối thẳng sang E; N kề bên trái D; E nối thẳng sang F; O kề bên trái E; G kề bên trái F; G nối thẳng sang H; H nằm trong giao lộ; I nối thẳng sang J; J nối thẳng sang K; K nối thẳng sang L; K nằm trong giao lộ; L nối thẳng sang M; M nối thẳng sang N; N nối thẳng sang O; O nối thẳng sang G.

## CI-c3c7f4af-1

Khoảng nên xem trước 2.7–5.7 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,6.8,5.8,0.3,2.9,1,A,L,0.0,0.0
0.5,7.6,6.6,0.8,2.9,0,A,L,-0.0,0.0
1.0,8.5,7.3,1.4,2.8,1,A,L,-0.1,0.0
1.5,9.2,8.1,2.1,2.6,2,B,L,-0.3,0.0
2.0,9.9,8.8,2.8,2.4,2,B,M,-0.5,0.0
2.5,10.6,8.6,3.7,2.3,1,C,M,-0.6,0.0
3.0*,11.1,6.9,5.3,2.2,1,C,M,-0.7,0.0
3.5*,11.4,6.1,7.7,2.0,1,C,M,-0.8,-0.0
4.0*,11.7,6.7,10.2,1.8,1,C,N,-1.0,-0.0
4.5*,12.1,7.5,12.6,1.6,1,D,N,-1.2,0.0
5.0*,12.4,8.1,14.9,1.4,1,E,N,-1.4,0.1
5.5*,12.6,8.5,17.0,1.3,1,F,N,-1.6,0.1
6.0,12.8,8.7,19.1,1.2,1,F,N,-1.6,0.1
6.5,13.2,9.1,21.2,1.2,0,G,E,-1.6,0.1
7.0,13.4,9.4,23.3,1.2,0,H,E,-1.5,0.1
7.5,13.6,9.4,25.3,1.3,0,I,E,-1.4,0.1
8.0,13.8,9.4,27.5,1.3,0,I,F,-1.4,0.1
8.5,13.9,9.4,29.7,1.4,0,J,F,-1.3,0.2
9.0,14.0,9.6,32.0,1.4,0,J,G,-1.3,0.2
10.0,14.4,10.8,36.2,1.4,0,K,H,-1.3,0.2
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; B nối thẳng sang C; C nối thẳng sang D; D nằm trong giao lộ; E nối thẳng sang F; D kề bên trái E; E nằm trong giao lộ; F nối thẳng sang G; G nối thẳng sang H; I nối thẳng sang J; J nối thẳng sang K; K nằm trong giao lộ; L nối thẳng sang M; A kề bên trái L; L nằm trong giao lộ; M nối thẳng sang N; B kề bên trái M; N nối thẳng sang E; C kề bên trái N.

## CI-c3c7f4af-2

Khoảng nên xem trước 4.6–7.6 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,5.8,0.0,9.3,3.0,1,A,I,0.0,0.0
1.0,7.3,0.5,13.8,3.0,1,A,I,0.0,-0.0
2.0,8.8,4.7,18.9,2.9,1,B,I,0.0,-0.1
2.5,8.6,4.0,21.4,2.8,1,B,J,0.0,0.1
3.0,6.9,4.5,22.7,2.7,2,B,J,0.0,0.3
3.5,6.1,5.4,23.2,2.6,2,B,J,-0.0,0.6
4.0,6.7,6.1,23.5,2.5,3,C,J,-0.0,1.0
4.5,7.5,6.7,23.9,2.3,3,C,J,0.0,1.3
5.0*,8.1,7.3,24.2,2.1,2,C,J,0.1,1.5
5.5*,8.5,8.0,24.5,1.9,2,C,J,0.1,1.9
6.0*,8.7,8.6,24.6,1.7,2,C,K,0.1,2.2
6.5*,9.1,8.9,24.7,1.5,2,D,K,0.1,1.4
7.0*,9.4,9.0,24.8,1.4,2,D,K,0.1,0.9
7.5*,9.4,9.4,24.8,1.3,1,D,L,0.1,1.0
8.0,9.4,9.6,24.8,1.2,1,E,L,0.1,1.3
8.5,9.4,9.5,24.7,1.1,1,E,L,0.2,1.6
9.0,9.6,9.6,24.6,1.1,1,F,C,0.2,1.8
9.5,10.2,9.7,24.7,1.0,1,F,C,0.2,2.0
10.0,10.8,9.6,25.2,0.9,1,G,D,0.2,2.2
10.5,11.4,9.7,26.0,0.8,1,H,D,0.2,2.3
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; D nằm trong giao lộ; E nối thẳng sang F; F nối thẳng sang G; I nối thẳng sang J; J nối thẳng sang K; A kề bên trái J; J nằm trong giao lộ; K nối thẳng sang L; B kề bên trái K; C kề bên trái L.

## CI-c3c7f4af-3

Khoảng nên xem trước 5.8–8.8 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,4.8,0.0,0.7,3.4,2,A,G,0.0,0.0
1.0,5.6,0.5,4.0,3.2,2,A,G,0.1,-0.0
2.0,7.8,4.7,7.8,3.0,0,A,G,0.1,-0.1
3.0,9.1,4.5,12.1,3.1,1,A,H,0.2,0.3
3.5,8.8,5.4,13.6,3.0,2,B,H,0.2,0.6
4.0,7.2,6.1,14.2,2.9,1,B,H,0.1,1.0
4.5,6.0,6.7,14.3,2.8,2,B,H,0.1,1.3
5.0,6.1,7.3,14.0,2.7,2,B,H,0.1,1.5
5.5,6.9,8.0,13.7,2.5,3,C,H,0.1,1.9
6.0*,7.9,8.6,13.4,2.2,3,C,I,0.1,2.2
6.5*,8.6,8.9,13.2,2.0,3,C,I,0.1,1.4
7.0*,8.6,9.0,12.9,1.8,3,C,I,0.1,0.9
7.5*,8.6,9.4,12.5,1.6,2,C,J,0.1,1.0
8.0*,9.0,9.6,12.3,1.5,2,D,J,0.1,1.3
8.5*,9.4,9.5,12.2,1.4,1,D,J,0.1,1.6
9.0,9.7,9.6,12.2,1.2,2,E,C,0.1,1.8
9.5,10.1,9.7,12.3,1.1,1,E,C,0.1,2.0
10.0,10.0,9.6,12.5,1.0,1,E,D,0.1,2.2
10.5,9.8,9.7,12.6,0.9,1,F,D,0.1,2.3
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; D nằm trong giao lộ; E nối thẳng sang F; G nối thẳng sang H; H nối thẳng sang I; A kề bên trái H; H nằm trong giao lộ; I nối thẳng sang J; B kề bên trái I; C kề bên trái J.

## CI-c3c7f4af-4

Khoảng nên xem trước 8.9–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.0,0.3,8.9,-3.7,0,A,G,0.0,0.0
1.0,0.5,0.4,9.8,-3.7,0,A,G,-0.0,-0.1
2.0,4.7,4.2,10.3,-3.7,0,A,G,-0.1,-0.1
3.0,4.5,5.1,10.7,-3.5,0,B,G,0.3,-0.1
4.0,6.1,5.9,11.0,-3.3,0,B,H,1.0,-0.0
5.0,7.3,7.3,10.8,-3.2,1,B,I,1.5,-0.0
6.0,8.6,8.5,10.6,-3.1,0,C,I,2.2,-0.0
6.5,8.9,8.9,10.5,-3.0,3,C,I,1.4,-0.1
7.0,9.0,9.6,10.2,-2.9,3,C,I,0.9,-0.1
7.5,9.4,10.3,9.8,-2.7,2,D,J,1.0,-0.1
8.0,9.6,10.9,9.1,-2.5,2,D,J,1.3,-0.1
8.5,9.5,11.4,8.4,-2.3,2,D,J,1.6,-0.1
9.0*,9.6,11.1,7.6,-2.0,1,E,E,1.8,-0.1
9.5*,9.7,10.9,6.9,-1.9,0,E,E,2.0,0.0
10.0*,9.6,10.8,6.3,-1.8,1,F,E,2.2,0.0
10.5*,9.7,10.6,6.0,-1.7,1,F,E,2.3,0.1
```

Quan hệ làn: A nối thẳng sang B; H kề bên trái A; B nối thẳng sang C; I kề bên trái B; B nằm trong giao lộ; C nối thẳng sang D; J kề bên trái C; E kề bên trái D; E nối thẳng sang F; F nằm trong giao lộ; G nối thẳng sang H; H nối thẳng sang I; I nối thẳng sang J; I nằm trong giao lộ; J nối thẳng sang E.

## CI-c3caebe5-1

Khoảng nên xem trước 5.6–8.6 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,11.0,4.4,13.5,-4.1,1,A,I,0.0,0.0
1.0,11.9,9.3,15.8,-4.2,1,B,I,0.0,0.0
2.0,12.7,9.7,18.6,-4.3,1,B,J,-0.0,0.1
3.0,13.5,10.0,22.1,-4.4,1,C,K,-0.1,0.1
3.5,13.9,10.4,24.0,-4.3,2,D,K,-0.1,0.1
4.0,14.5,10.7,25.9,-4.3,2,D,K,-0.3,0.2
4.5,14.8,11.0,27.8,-4.3,2,E,K,-0.4,0.2
5.0,15.1,11.4,29.7,-4.1,2,F,L,-0.3,0.2
5.5,15.3,11.9,31.7,-3.8,4,F,L,-0.1,0.1
6.0*,15.6,12.1,33.6,-3.2,5,F,M,0.1,0.0
6.5*,15.9,12.5,35.4,-2.5,5,G,M,0.4,-0.1
7.0*,16.2,12.7,37.1,-1.7,5,G,M,0.7,-0.2
7.5*,16.5,13.0,38.8,-1.0,4,H,N,0.6,-0.3
8.0*,16.8,13.2,40.6,-0.3,5,H,O,0.4,-0.4
8.5*,17.0,13.2,42.4,0.4,5,H,O,0.2,-0.5
9.0,17.0,13.2,44.3,1.2,6,H,O,0.1,-0.8
9.5,17.2,13.2,46.3,2.0,6,H,P,-0.0,-1.2
10.0,17.3,13.2,48.3,3.0,6,H,P,-0.0,-1.7
10.5,17.4,13.1,50.4,4.0,6,-,H,0.1,-2.2
```

Quan hệ làn: A nối thẳng sang B; J kề bên trái A; B nối thẳng sang C; K kề bên trái B; C nối thẳng sang D; L kề bên trái C; C nằm trong giao lộ; D nối thẳng sang E; M kề bên trái D; E nối thẳng sang F; N kề bên trái E; F nối thẳng sang G; O kề bên trái F; G nối thẳng sang H; P kề bên trái G; I nối thẳng sang J; J nối thẳng sang K; K nối thẳng sang L; L nối thẳng sang M; L nằm trong giao lộ; M nối thẳng sang N; N nối thẳng sang O; O nối thẳng sang P.

## CI-c3e3d987-1

Khoảng nên xem trước 2.2–5.2 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.2,0.1,19.2,-6.6,82,A,D,0.0,0.0
0.5,0.1,3.3,18.1,-6.5,82,A,D,-0.0,0.0
1.0,0.0,2.4,16.7,-6.5,82,A,D,-0.0,0.0
1.5,0.0,2.4,15.5,-6.2,83,A,D,-0.1,0.0
2.0,1.4,2.9,14.4,-5.3,80,A,D,-0.1,0.0
2.5*,2.7,3.5,13.3,-4.3,74,A,D,-0.2,-0.0
3.0*,3.2,4.1,12.1,-3.2,64,A,D,-0.2,0.0
3.5*,3.5,4.2,11.1,-2.0,54,A,E,-0.4,0.0
4.0*,4.4,4.0,10.9,-0.8,40,A,E,-0.6,0.0
4.5*,5.6,3.8,11.4,0.1,26,A,E,-0.5,0.1
5.0*,6.5,3.7,12.5,0.7,16,B,E,0.1,0.1
5.5,7.5,3.9,14.2,1.1,10,B,E,0.5,0.1
6.0,8.6,3.1,16.5,1.5,5,B,E,0.8,0.1
6.5,9.5,2.9,19.6,1.8,3,C,E,1.2,0.1
7.0,10.3,3.4,23.1,2.1,2,C,E,1.5,0.1
7.5,11.2,4.0,26.7,2.4,2,C,E,1.8,0.1
8.0,12.1,4.7,30.4,2.6,1,C,E,2.0,0.1
9.0,12.8,6.2,37.3,3.0,1,C,B,2.4,0.0
10.0,12.5,7.6,42.9,3.0,0,C,B,2.4,0.0
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; C kề bên trái B; D nối thẳng sang E; E nối thẳng sang B; E nằm trong giao lộ.

## CI-c3ec0e1e-1

Khoảng nên xem trước 0.2–3.2 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,2.8,2.1,2.0,-3.2,0,A,F,0.0,0.0
0.5*,3.2,2.1,2.5,-3.2,1,A,F,0.0,-0.0
1.0*,4.4,2.3,3.7,-2.8,7,A,F,0.4,-0.0
1.5*,6.0,2.6,5.3,-2.0,15,A,F,1.3,-0.0
2.0*,7.2,3.1,7.2,-0.9,18,B,F,2.3,-0.0
2.5*,8.1,3.5,9.3,-0.1,15,B,F,3.2,-0.0
3.0*,9.1,3.8,11.8,0.4,9,B,B,3.7,-0.0
3.5,9.6,3.9,14.6,0.5,5,C,B,3.8,0.0
4.0,10.2,3.9,17.6,0.3,0,C,B,3.6,0.0
4.5,10.7,4.0,21.0,0.1,2,C,B,3.3,0.0
5.0,11.4,4.1,24.7,-0.2,2,C,B,3.1,0.0
5.5,11.9,4.3,28.5,-0.3,2,D,B,2.9,0.0
6.0,11.9,4.7,32.0,-0.4,1,D,B,2.9,0.0
7.0,10.3,4.9,38.0,-0.7,1,D,B,2.7,0.0
8.0,9.0,5.5,42.4,-0.7,1,E,C,2.6,0.0
9.0,8.9,5.2,46.0,-0.7,0,E,C,2.7,0.0
10.0,8.7,3.7,50.5,-0.7,0,E,C,2.8,0.0
```

Quan hệ làn: B kề bên trái A; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; D nằm trong giao lộ; F nối thẳng sang B.

## CI-c40dcd62-1

Khoảng nên xem trước 9.0–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,13.8,13.0,45.3,-3.3,1,A,D,0.0,0.0
1.0,13.7,13.2,46.2,-3.2,1,A,D,0.1,-0.1
2.0,13.8,13.4,46.7,-3.5,1,A,D,-0.1,-0.2
3.0,13.8,13.7,47.2,-3.5,1,A,D,-0.2,-0.2
4.0,13.7,14.0,46.9,-3.4,0,A,E,-0.2,-0.3
5.0,12.3,14.5,46.2,-3.2,1,A,E,0.0,-0.2
6.0,11.5,14.5,43.8,-3.2,0,A,E,0.1,-0.1
6.5,11.5,14.6,41.9,-3.0,2,A,E,0.2,-0.2
7.0,11.5,14.6,40.1,-2.9,1,B,E,0.3,-0.3
7.5,11.4,14.7,38.2,-2.9,2,B,E,0.4,-0.4
8.0,11.3,14.9,36.7,-2.8,6,B,E,0.5,-0.5
8.5,11.1,14.8,34.9,-2.6,6,C,E,0.5,-0.4
9.0*,10.5,14.4,32.6,-2.3,7,C,E,0.5,-0.4
9.5*,9.8,14.5,31.3,-2.2,7,C,E,0.4,-0.4
10.0*,9.5,14.5,29.5,-2.0,7,C,E,0.3,-0.4
10.5*,9.6,14.5,26.7,-1.7,8,C,F,0.3,-0.3
```

Quan hệ làn: A nối thẳng sang B; E kề bên trái A; B nối thẳng sang C; F kề bên trái B; D nối thẳng sang E; E nối thẳng sang F.

## CI-c41f7d69-1

Khoảng nên xem trước 0.9–3.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,1.7,10.9,30.3,-3.2,0,A,A,0.0,0.0
0.5,1.8,10.3,26.7,-3.0,5,A,A,0.2,0.3
1.0*,2.0,9.7,22.7,-2.6,18,B,E,0.6,0.9
1.5*,2.0,9.1,18.6,-2.1,19,B,E,1.1,1.4
2.0*,2.3,8.5,15.4,-1.6,22,C,E,1.5,1.8
2.5*,2.5,7.5,12.7,-1.1,23,C,E,2.1,2.2
3.0*,2.6,6.5,10.5,-0.7,19,C,E,2.5,2.4
3.5*,2.5,5.7,8.9,-0.4,13,C,E,2.7,2.5
4.0,2.2,4.9,7.5,-0.3,10,C,E,2.9,2.5
4.5,1.4,3.9,6.2,-0.2,8,C,E,3.0,2.5
5.0,0.6,3.3,5.4,-0.2,12,C,E,3.0,2.5
5.5,0.9,2.6,5.1,-0.3,12,C,E,2.9,2.5
6.0,1.0,1.3,5.1,-0.3,6,C,C,2.9,2.6
6.5,1.5,0.2,5.7,-0.2,4,C,C,2.9,2.6
7.0,2.4,0.3,6.8,-0.2,4,C,C,2.9,2.7
8.0,4.6,0.5,10.0,0.0,0,C,C,3.0,2.7
9.0,6.2,2.3,13.8,0.1,1,D,C,3.1,2.5
10.0,7.9,5.5,15.2,0.2,0,D,C,3.1,2.6
```

Quan hệ làn: A nối thẳng sang B; E kề bên trái A; C kề bên trái B; C nối thẳng sang D; D nằm trong giao lộ; E nối thẳng sang C.

## CI-c44f9fc1-1

Khoảng nên xem trước 8.5–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.0,0.0,13.3,3.4,1,A,H,0.0,0.0
1.0,4.5,0.0,16.0,3.5,0,A,H,-0.1,0.0
2.0,5.8,3.7,18.9,3.8,2,A,H,0.1,0.0
3.0,8.4,3.7,23.1,4.0,1,A,H,0.2,0.1
4.0,9.9,6.5,26.4,4.0,1,A,H,0.3,0.2
5.0,11.5,7.8,30.0,3.6,2,B,H,-0.2,0.4
5.5,11.9,8.1,31.8,3.4,2,C,I,-0.3,0.3
6.0,12.5,8.9,33.4,3.4,0,C,I,-0.5,0.1
6.5,12.4,10.4,34.6,3.4,0,D,I,-0.6,0.0
7.0,12.4,11.3,35.4,3.4,0,D,I,-0.8,-0.0
7.5,13.1,11.8,36.0,3.3,1,E,I,-0.7,-0.0
8.0,13.2,12.1,36.7,3.1,3,E,I,-0.6,-0.1
8.5*,13.1,12.6,37.0,2.8,3,E,I,-0.2,-0.2
9.0*,13.0,13.1,37.1,2.5,4,F,J,0.2,-0.3
9.5*,12.8,13.5,36.8,2.1,4,F,K,0.4,-0.4
10.0*,12.7,14.0,36.2,1.6,5,G,K,0.4,-0.5
10.5*,12.8,14.3,35.7,1.1,5,G,L,0.4,-0.9
```

Quan hệ làn: A nối thẳng sang C; A nằm trong giao lộ; B nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; D nối thẳng sang E; E nối thẳng sang F; F nối thẳng sang G; H nối thẳng sang I; I nối thẳng sang J; A kề bên trái I; I nằm trong giao lộ; J nối thẳng sang K; C kề bên trái J; K nối thẳng sang L; D kề bên trái K; E kề bên trái L.

## CI-c4603f4c-1

Khoảng nên xem trước 4.7–7.7 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,18.4,15.3,14.2,-3.4,3,A,F,0.0,0.0
1.0,18.2,15.5,16.7,-3.5,3,B,F,-0.1,-0.0
2.0,18.7,15.5,19.9,-3.7,2,B,G,-0.3,-0.0
2.5,18.7,15.5,21.5,-3.8,2,B,G,-0.3,-0.0
3.0,18.7,15.5,23.1,-3.7,3,B,G,-0.2,-0.0
3.5,18.7,15.4,24.7,-3.7,3,B,G,-0.2,-0.0
4.0,18.9,15.5,26.5,-3.5,4,C,G,-0.0,-0.0
4.5,19.2,15.4,28.3,-3.2,4,C,G,0.3,0.0
5.0*,19.0,15.5,30.1,-2.8,5,C,G,0.6,0.0
5.5*,18.9,15.5,31.8,-2.3,5,C,G,1.1,0.0
6.0*,18.9,15.5,33.4,-1.9,5,D,D,1.5,0.0
6.5*,18.9,15.5,35.1,-1.5,4,D,D,1.9,0.0
7.0*,18.9,15.6,36.7,-1.1,4,D,D,2.3,-0.0
7.5*,18.9,15.3,38.4,-0.7,4,D,D,2.7,-0.0
8.0,18.9,15.3,40.2,-0.5,3,D,D,2.9,-0.0
8.5,18.9,15.5,41.9,-0.4,1,D,D,2.9,0.0
9.0,18.7,15.7,43.5,-0.3,0,D,D,3.1,-0.0
9.5,18.8,15.6,45.2,-0.1,0,D,D,3.3,-0.0
10.0,18.7,15.6,46.9,0.1,0,E,D,3.5,0.0
10.5,19.0,15.6,48.6,0.2,0,E,D,3.6,0.0
```

Quan hệ làn: A nối thẳng sang B; F kề bên trái A; B nối thẳng sang C; G kề bên trái B; D kề bên trái C; D nối thẳng sang E; F nối thẳng sang G; F nằm trong giao lộ; G nối thẳng sang D.

## CI-c4603f4c-2

Khoảng nên xem trước 8.7–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,18.4,18.4,77.2,-10.6,3,A,F,0.0,0.0
1.0,18.2,19.4,76.5,-10.5,3,B,G,-0.1,0.5
2.0,18.7,20.3,77.5,-8.0,3,B,G,-0.3,0.8
3.0,18.7,21.3,76.3,-6.8,4,B,H,-0.2,0.6
4.0,18.9,22.2,77.9,-2.3,4,C,H,-0.0,0.4
5.0,19.0,22.8,76.4,0.3,5,C,I,0.6,0.0
6.0,18.9,24.2,71.4,1.4,5,D,B,1.5,-0.3
6.5,18.9,24.9,68.3,1.9,4,D,B,1.9,-0.5
7.0,18.9,25.8,64.8,2.4,4,D,B,2.3,-0.7
7.5,18.9,26.3,61.1,2.8,4,D,C,2.7,-0.9
8.0,18.9,26.5,57.3,2.9,3,D,C,2.9,-1.0
8.5,18.9,26.7,53.4,3.0,0,D,C,2.9,-1.2
9.0*,18.7,26.6,50.0,2.6,4,D,C,3.1,-1.4
9.5*,18.8,26.2,46.8,2.3,3,D,C,3.3,-1.5
10.0*,18.7,25.8,43.3,1.9,3,E,C,3.5,-1.5
10.5*,19.0,25.5,39.4,1.4,3,E,C,3.6,-1.5
```

Quan hệ làn: A nối thẳng sang B; H kề bên trái A; B nối thẳng sang C; I kề bên trái B; D kề bên trái C; D nối thẳng sang E; G nối thẳng sang H; H nối thẳng sang I; H nằm trong giao lộ; I nối thẳng sang D.

## CI-c49759ef-1

Khoảng nên xem trước 0.0–2.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0*,5.6,4.0,11.3,-2.9,1,A,F,0.0,0.0
0.5*,5.7,7.9,10.6,-2.7,3,A,F,0.2,0.0
1.0*,5.6,7.8,9.6,-2.2,8,B,F,0.7,-0.0
1.5*,5.7,7.7,8.6,-1.3,15,C,F,1.5,-0.0
2.0*,6.1,7.0,8.0,-0.2,19,C,F,2.6,-0.1
2.5*,6.1,6.0,7.6,0.9,22,C,F,3.8,-0.1
3.0,5.5,5.3,7.3,1.8,22,D,C,4.3,-0.1
3.5,4.6,5.0,7.0,2.5,21,D,C,4.4,-0.1
4.0,3.6,5.0,6.3,3.0,18,E,C,4.5,-0.1
4.5,2.6,5.2,5.2,3.2,15,E,C,4.6,-0.0
5.0,2.0,5.9,3.5,3.4,12,E,C,4.7,-0.0
5.5,1.2,6.6,1.0,3.5,10,E,C,4.8,0.0
6.0,0.9,7.4,0.0,3.7,8,E,G,4.9,0.1
7.0,0.7,8.9,-0.3,3.9,10,E,H,5.1,0.0
8.0,0.0,10.4,-10.0,3.9,10,E,H,5.1,-0.0
9.0,0.0,11.4,-21.0,3.9,10,E,I,5.1,-0.0
10.0,0.0,12.2,-33.0,3.9,9,E,I,5.1,0.0
```

Quan hệ làn: F kề bên trái A; A nằm trong giao lộ; C kề bên trái B; C nối thẳng sang G; D nối thẳng sang E; F nằm trong giao lộ; G nối thẳng sang H; H nối thẳng sang I; I nằm trong giao lộ.

## CI-c4b96f73-1

Khoảng nên xem trước 7.0–10.0 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,11.1,10.1,1.9,2.6,0,A,D,0.0,0.0
1.0,10.9,10.9,2.2,2.6,0,A,D,-0.0,-0.1
2.0,10.9,10.2,2.7,2.7,1,B,D,-0.0,-0.3
3.0,11.1,10.5,3.3,2.6,0,B,E,-0.0,-0.5
4.0,10.9,10.5,3.8,2.7,0,B,E,-0.0,-0.4
4.5,11.0,10.4,4.1,2.6,0,B,E,-0.1,-0.4
5.0,11.1,10.2,4.4,2.6,0,B,E,-0.1,-0.4
5.5,11.0,10.3,4.7,2.6,0,B,E,-0.1,-0.3
6.0,10.9,10.7,4.9,2.5,0,B,E,-0.1,-0.3
6.5,10.5,10.9,4.7,2.5,0,B,E,-0.1,-0.2
7.0*,10.4,11.2,4.4,2.4,0,B,E,-0.1,-0.2
7.5*,10.6,10.8,4.3,2.3,3,B,E,-0.3,-0.2
8.0*,11.0,10.3,4.7,1.8,7,B,E,-0.6,-0.2
8.5*,11.2,9.7,5.3,0.9,10,B,E,-1.0,-0.2
9.0*,11.1,10.0,5.5,-0.0,9,B,E,-1.5,0.1
9.5*,10.9,10.9,5.4,-0.8,7,C,E,-1.9,0.6
10.0*,10.8,11.5,5.1,-1.5,5,C,B,-2.3,1.1
10.5,10.7,12.2,4.3,-1.8,3,C,F,-2.5,1.5
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang F; F kề bên trái C; D nối thẳng sang E; A kề bên trái D; E nối thẳng sang C; B kề bên trái E.

## CI-c4ce7579-1

Khoảng nên xem trước 6.7–9.7 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,20.5,15.5,-3.1,-3.5,0,A,J,0.0,0.0
1.0,20.0,15.5,-0.0,-3.5,0,B,K,0.0,0.0
2.0,19.1,15.4,0.0,-3.5,1,C,L,-0.0,0.0
3.0,18.4,15.4,0.0,-3.3,1,D,M,-0.0,-0.1
4.0,17.9,15.4,2.5,-3.4,1,E,N,-0.2,-0.1
4.5,17.6,15.1,3.9,-3.4,1,E,N,-0.3,-0.1
5.0,17.0,15.1,5.0,-3.5,1,E,N,-0.3,-0.1
5.5,16.4,15.2,5.7,-3.5,1,E,N,-0.3,-0.1
6.0,16.0,15.1,6.4,-3.5,1,E,N,-0.3,-0.0
6.5,16.0,15.0,6.8,-3.3,2,F,N,-0.0,0.0
7.0*,15.9,14.8,7.4,-2.8,3,F,O,0.5,0.0
7.5*,15.6,14.4,8.0,-2.2,5,F,O,1.1,0.0
8.0*,15.3,13.9,8.6,-1.5,5,G,O,1.8,-0.0
8.5*,14.4,13.4,9.0,-0.8,5,G,O,2.5,-0.0
9.0*,13.7,12.8,9.4,-0.2,4,G,G,3.0,-0.1
9.5*,12.7,12.1,9.6,0.1,3,H,G,3.5,-0.1
10.0,11.5,11.2,9.7,0.3,2,I,G,3.6,-0.1
10.5,10.2,10.2,9.7,0.4,2,I,G,3.5,-0.1
```

Quan hệ làn: A nối thẳng sang B; J kề bên trái A; B nối thẳng sang C; K kề bên trái B; C nối thẳng sang D; L kề bên trái C; C nằm trong giao lộ; D nối thẳng sang E; M kề bên trái D; E nối thẳng sang F; N kề bên trái E; O kề bên trái F; F nằm trong giao lộ; G nối thẳng sang H; H nối thẳng sang I; J nối thẳng sang K; K nối thẳng sang L; L nối thẳng sang M; L nằm trong giao lộ; M nối thẳng sang N; N nối thẳng sang O; O nối thẳng sang G; O nằm trong giao lộ.

## CI-c4ce7579-2

Khoảng nên xem trước 6.8–9.8 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,20.5,16.9,12.8,-4.0,0,A,J,0.0,0.0
1.0,20.0,17.2,15.5,-4.1,0,B,K,0.0,0.2
2.0,19.1,17.0,17.7,-4.1,0,C,L,-0.0,0.4
3.0,18.4,16.5,20.1,-4.0,1,D,M,-0.0,0.5
4.0,17.9,16.2,22.1,-3.9,1,E,N,-0.2,0.8
4.5,17.6,15.9,23.2,-3.9,1,E,N,-0.3,0.8
5.0,17.0,15.6,23.9,-3.8,2,E,N,-0.3,0.7
5.5,16.4,15.7,24.3,-3.7,1,E,O,-0.3,0.7
6.0,16.0,15.7,24.6,-3.6,2,E,O,-0.3,0.6
6.5,16.0,15.5,24.8,-3.3,3,F,O,-0.0,0.6
7.0*,15.9,15.2,25.1,-2.9,3,F,O,0.5,0.5
7.5*,15.6,15.1,25.4,-2.2,4,F,O,1.1,0.4
8.0*,15.3,15.0,25.4,-1.6,5,G,O,1.8,0.4
8.5*,14.4,14.7,25.4,-0.9,5,G,P,2.5,0.3
9.0*,13.7,13.6,25.5,-0.4,5,G,P,3.0,0.2
9.5*,12.7,12.9,25.3,0.1,4,H,P,3.5,0.2
10.0,11.5,12.7,24.6,0.3,3,I,G,3.6,0.2
10.5,10.2,12.5,23.6,0.6,3,I,G,3.5,0.2
```

Quan hệ làn: A nối thẳng sang B; K kề bên trái A; B nối thẳng sang C; L kề bên trái B; C nối thẳng sang D; M kề bên trái C; C nằm trong giao lộ; D nối thẳng sang E; N kề bên trái D; E nối thẳng sang F; O kề bên trái E; P kề bên trái F; F nằm trong giao lộ; G nối thẳng sang H; H nối thẳng sang I; J nối thẳng sang K; K nối thẳng sang L; L nối thẳng sang M; M nối thẳng sang N; M nằm trong giao lộ; N nối thẳng sang O; O nối thẳng sang P; P nối thẳng sang G; P nằm trong giao lộ.

## CI-c4d44857-1

Khoảng nên xem trước 7.9–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.0,0.0,3.1,2.8,0,A,C,0.0,0.0
1.0,0.0,0.0,3.1,2.8,0,A,C,0.0,0.0
2.0,0.0,0.0,3.1,2.8,0,A,C,-0.0,0.0
3.0,0.0,0.0,3.1,2.8,0,A,C,0.0,0.0
4.0,0.0,0.0,3.1,2.8,0,A,C,0.0,0.0
5.0,0.1,0.0,3.9,2.8,0,A,C,0.0,0.0
5.5,2.6,0.0,5.0,2.8,1,A,C,0.0,0.0
6.0,3.4,0.0,6.1,2.8,0,A,C,-0.0,0.0
6.5,3.3,0.0,7.7,2.8,1,A,C,-0.0,0.0
7.0,4.2,0.0,9.8,2.7,1,A,C,-0.1,0.0
7.5,5.0,0.0,12.4,2.6,5,A,C,-0.1,0.0
8.0*,5.7,0.0,14.9,2.4,5,A,C,-0.1,0.0
8.5*,5.9,0.0,16.6,2.2,4,A,C,-0.0,0.0
9.0*,6.3,3.6,17.1,1.9,4,A,D,-0.1,0.0
9.5*,6.5,8.1,18.0,1.6,4,A,D,-0.1,0.1
10.0*,7.2,6.2,19.1,1.2,5,A,D,-0.3,0.1
10.5*,7.7,6.5,19.4,0.7,5,B,D,-0.4,0.1
```

Quan hệ làn: A nối thẳng sang B; B nằm trong giao lộ; C nối thẳng sang D; A kề bên trái D.

## CI-c5015629-1

Khoảng nên xem trước 3.5–6.5 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.1,0.0,5.9,17.1,71,A,G,0.0,0.0
0.5,0.0,0.0,5.9,17.0,71,A,G,-0.0,0.0
1.0,0.9,0.0,5.9,16.4,70,A,G,-0.0,0.0
1.5,2.3,0.0,6.1,15.5,70,B,G,-0.1,0.0
2.0,3.0,0.1,6.2,14.2,70,B,G,-0.1,0.0
2.5,3.7,0.8,6.2,12.5,69,B,G,-0.2,-0.0
3.0,4.5,1.6,6.0,10.5,66,C,G,-0.3,-0.0
3.5*,5.3,2.3,5.4,8.2,63,B,G,-0.9,-0.0
4.0*,5.8,2.8,4.9,5.9,58,B,G,-0.9,-0.0
4.5*,6.0,2.5,4.7,3.6,49,B,H,-0.9,-0.0
5.0*,6.1,2.1,5.3,1.6,37,D,H,-0.9,-0.0
5.5*,6.4,1.7,7.0,0.0,26,D,I,-0.1,-0.1
6.0*,7.0,1.1,9.5,-1.3,26,D,I,0.2,-0.1
6.5*,7.5,1.0,12.4,-2.6,24,E,I,0.5,-0.2
7.0,7.7,1.1,15.3,-3.9,23,E,I,0.6,-0.2
7.5,7.9,1.3,18.2,-5.2,21,E,I,0.9,-0.2
8.0,8.3,1.6,21.4,-6.3,19,E,J,1.4,-0.4
8.5,8.5,1.9,24.4,-7.7,20,E,J,1.7,-0.6
9.0,8.5,2.4,27.1,-9.7,24,E,I,1.4,-1.0
9.5,8.8,2.7,29.9,-11.8,25,E,I,1.1,-1.2
10.0,9.1,3.2,32.8,-13.7,24,F,I,1.1,-1.5
```

Quan hệ làn: A nối thẳng sang C; A nối thẳng sang B; B nối thẳng sang E; B nằm trong giao lộ; C nằm trong giao lộ; D nối thẳng sang E; D nằm trong giao lộ; E nối thẳng sang F; G nối thẳng sang H; G nối thẳng sang I; G nối thẳng sang J; H nằm trong giao lộ; I nối thẳng sang E; I nằm trong giao lộ; J nằm trong giao lộ.

## CI-c5100ec3-1

Khoảng nên xem trước 0.3–3.3 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,8.7,6.0,0.0,3.2,1,A,H,0.0,0.0
0.5*,9.0,5.7,0.0,3.2,2,A,H,0.0,0.0
1.0*,9.2,5.7,0.5,3.3,6,B,H,0.0,0.0
1.5*,9.2,5.6,2.7,2.2,13,C,H,0.1,-0.1
2.0*,9.3,5.3,4.3,1.2,13,C,H,0.0,0.0
2.5*,9.1,5.3,5.7,0.3,8,C,I,0.1,0.7
3.0*,8.7,5.4,7.6,0.1,1,C,C,0.1,1.4
3.5,8.8,5.2,10.1,0.3,8,C,C,0.1,1.8
4.0,9.5,4.9,11.9,1.4,23,D,C,0.1,2.4
4.5,9.6,5.1,14.1,-3.2,142,D,C,-0.0,2.9
5.0,9.3,5.1,15.5,4.6,19,D,C,-0.1,3.2
5.5,8.9,5.0,17.5,6.1,19,D,C,-0.1,3.3
6.0,9.1,4.5,19.7,7.7,19,D,C,-0.1,3.2
7.0,10.0,3.8,24.8,11.0,22,E,C,-0.1,2.7
8.0,9.9,2.8,31.4,14.3,22,F,D,-0.1,1.5
9.0,10.6,2.5,38.5,17.7,22,F,J,-0.1,0.4
10.0,10.2,0.6,47.2,21.1,22,G,J,-0.1,0.1
```

Quan hệ làn: A nối thẳng sang C; A nằm trong giao lộ; B nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; D nối thẳng sang E; E nối thẳng sang F; F nối thẳng sang G; G nằm trong giao lộ; H nối thẳng sang I; A kề bên trái H; H nằm trong giao lộ; I nối thẳng sang J; C kề bên trái I; D kề bên trái J.
