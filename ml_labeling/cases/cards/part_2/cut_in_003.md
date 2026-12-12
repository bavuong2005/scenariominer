# Cut-in, phần 2, lô 3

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

## CI-394c6ca5-2

Khoảng nên xem trước 3.5–6.5 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.2,4.9,0.0,3.3,1,A,F,0.0,0.0
0.5,6.2,4.5,0.0,3.4,1,A,F,0.0,-0.0
1.0,5.9,4.5,0.5,3.4,1,A,G,0.1,-0.1
1.5,5.4,4.9,0.9,3.2,4,A,G,0.1,-0.1
2.0,5.0,5.2,1.1,3.0,5,A,G,0.1,0.0
2.5,4.8,4.8,1.3,2.8,4,A,G,0.2,0.5
3.0,4.7,4.4,1.5,2.7,3,A,G,0.2,1.3
3.5*,4.6,4.0,1.9,2.5,5,A,-,0.2,2.4
4.0*,4.7,3.6,2.2,2.2,6,A,-,0.2,3.4
4.5*,4.8,3.9,2.6,2.0,6,A,-,0.2,4.1
5.0*,5.0,4.2,3.2,1.7,6,A,-,0.3,4.7
5.5*,5.1,4.3,3.7,1.5,4,A,-,0.5,5.3
6.0*,5.2,4.7,4.0,1.3,3,B,-,0.7,5.7
6.5*,5.4,5.0,4.2,1.2,1,C,A,0.8,6.1
7.0,5.5,5.3,4.3,1.2,0,C,B,0.9,5.6
7.5,5.7,5.5,4.5,1.2,0,C,B,1.0,5.3
8.0,5.9,5.6,4.6,1.2,1,C,C,1.2,5.4
8.5,6.1,5.9,4.7,1.1,3,C,C,1.2,5.6
9.0,6.3,6.1,4.9,0.9,4,C,C,1.3,5.7
9.5,6.4,5.9,5.1,0.8,2,D,C,1.4,5.9
10.0,6.4,6.0,5.2,1.0,6,E,C,1.5,6.1
```

Quan hệ làn: A nối thẳng sang C; A nằm trong giao lộ; B nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; D nối thẳng sang E; F nối thẳng sang G; G nằm trong giao lộ.

## CI-39538f2f-1

Khoảng nên xem trước 2.4–5.4 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,11.6,9.3,14.2,-3.4,2,A,H,0.0,0.0
0.5,11.9,9.6,15.1,-3.4,2,A,H,0.0,0.0
1.0,12.3,9.9,16.4,-3.4,2,A,H,0.1,0.1
1.5,12.7,10.2,17.8,-3.3,2,A,H,0.3,0.1
2.0,13.3,10.4,19.4,-3.2,1,A,H,0.4,0.1
2.5*,13.8,10.7,20.9,-3.0,2,A,H,0.6,0.1
3.0*,14.0,10.8,22.5,-2.6,3,A,H,0.9,0.2
3.5*,14.4,11.1,24.2,-2.1,4,B,H,1.1,0.2
4.0*,14.8,11.2,26.0,-1.6,5,C,H,1.3,0.3
4.5*,15.1,11.2,27.9,-0.9,5,C,H,0.9,0.3
5.0*,15.3,11.8,29.7,-0.4,4,D,H,1.1,0.2
5.5,15.6,12.2,31.5,-0.0,2,E,H,1.2,0.1
6.0,15.9,12.2,33.4,0.2,1,E,I,1.3,-0.1
6.5,16.1,11.7,35.5,0.3,0,F,I,1.3,-0.4
7.0,16.4,11.3,38.0,0.3,0,F,D,1.4,-0.3
7.5,16.6,11.2,40.7,0.3,0,F,D,1.4,-0.1
8.0,16.7,11.6,43.3,0.3,0,G,D,1.4,0.2
9.0,17.2,12.6,48.2,0.3,0,G,E,1.3,-0.1
10.0,17.4,13.1,52.6,0.2,0,G,F,1.1,-0.2
```

Quan hệ làn: A nối thẳng sang B; H kề bên trái A; B nối thẳng sang C; I kề bên trái B; C nối thẳng sang E; D nối thẳng sang E; E nối thẳng sang F; F nối thẳng sang G; F nằm trong giao lộ; H nối thẳng sang I; I nối thẳng sang D.

## CI-39538f2f-2

Khoảng nên xem trước 5.6–8.6 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,9.3,8.4,8.5,3.3,1,A,F,0.0,0.0
1.0,9.9,9.7,9.3,3.4,0,A,G,0.1,0.0
2.0,10.4,11.1,8.8,3.4,0,A,G,0.1,-0.1
3.0,10.8,11.9,7.8,3.4,0,A,G,0.2,-0.1
3.5,11.1,12.3,7.2,3.4,0,A,G,0.2,-0.0
4.0,11.2,12.5,6.5,3.4,0,A,G,0.3,0.1
4.5,11.2,12.7,5.8,3.4,0,A,G,0.3,0.1
5.0,11.8,12.6,5.3,3.3,1,A,G,0.2,0.1
5.5,12.2,12.3,5.2,3.1,2,A,G,0.1,0.2
6.0*,12.2,12.1,5.2,2.8,3,B,G,-0.1,0.3
6.5*,11.7,12.0,5.2,2.3,5,B,H,-0.4,0.4
7.0*,11.3,12.1,4.8,1.8,6,C,H,-0.3,0.4
7.5*,11.2,11.9,4.5,1.2,6,C,I,-0.1,0.5
8.0*,11.6,11.2,4.7,0.6,5,C,I,0.2,0.3
8.5*,12.1,10.6,5.2,0.1,4,D,I,0.0,0.1
9.0,12.6,10.6,6.0,-0.3,3,D,D,-0.1,-0.1
9.5,12.9,10.4,7.3,-0.5,1,D,D,-0.2,0.1
10.0,13.1,10.3,8.7,-0.6,1,E,D,-0.2,0.3
10.5,13.1,10.4,9.7,-0.7,0,E,D,-0.2,0.5
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; E nằm trong giao lộ; F nối thẳng sang G; F nằm trong giao lộ; G nối thẳng sang H; A kề bên trái G; H nối thẳng sang I; B kề bên trái H; I nối thẳng sang D.

## CI-39538f2f-3

Khoảng nên xem trước 7.9–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,8.4,7.1,0.0,-3.3,0,A,F,0.0,0.0
1.0,9.7,8.3,0.0,-3.3,0,B,F,0.0,0.0
2.0,11.1,9.0,1.1,-3.5,0,B,G,-0.1,0.1
3.0,11.9,9.8,3.2,-3.6,0,B,G,-0.1,0.2
4.0,12.5,10.2,5.7,-3.5,1,B,G,0.1,0.3
5.0,12.6,10.7,7.7,-3.4,1,B,G,0.1,0.3
5.5,12.3,10.9,8.4,-3.3,1,B,G,0.2,0.3
6.0,12.1,11.1,8.9,-3.2,1,B,G,0.3,0.2
6.5,12.0,11.4,9.3,-3.0,1,C,G,0.4,0.2
7.0,12.1,11.5,9.7,-2.9,1,C,G,0.4,0.1
7.5,11.9,11.3,9.8,-2.6,2,D,G,0.5,0.1
8.0*,11.2,11.5,9.5,-2.3,2,D,H,0.3,0.0
8.5*,10.6,11.7,9.0,-2.1,1,D,H,0.1,-0.0
9.0*,10.6,11.5,8.7,-1.9,1,E,I,-0.1,0.2
9.5*,10.4,11.1,8.3,-1.6,2,E,I,0.1,0.9
10.0*,10.3,10.9,7.9,-1.4,1,E,I,0.3,1.4
10.5*,10.4,10.8,8.0,-1.2,1,E,E,0.5,1.6
```

Quan hệ làn: A nối thẳng sang B; F kề bên trái A; A nằm trong giao lộ; B nối thẳng sang C; G kề bên trái B; C nối thẳng sang D; H kề bên trái C; D nối thẳng sang E; F nối thẳng sang G; F nằm trong giao lộ; G nối thẳng sang H; H nối thẳng sang I; I nối thẳng sang E.

## CI-396642fc-1

Khoảng nên xem trước 0.0–3.0 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0*,0.2,6.1,6.5,2.6,11,A,B,0.0,0.0
0.5*,7.1,6.2,6.7,2.1,11,B,B,-0.4,-0.4
1.0*,6.1,6.2,6.7,1.5,10,B,B,-1.0,-0.9
1.5*,5.2,6.1,6.5,1.0,8,C,B,-1.4,-1.2
2.0*,4.3,5.8,6.9,0.7,6,D,B,-1.5,-1.2
2.5*,3.6,5.2,6.3,0.5,3,D,B,-1.6,-1.2
3.0*,2.9,4.4,5.7,0.4,2,D,B,-1.7,-1.1
3.5,2.3,3.4,5.4,0.4,1,D,B,-1.7,-1.1
4.0,1.7,2.0,5.2,0.4,0,D,B,-1.7,-1.1
4.5,1.1,0.8,5.1,0.4,0,D,B,-1.7,-1.1
5.0,0.7,0.2,5.4,0.4,0,D,B,-1.7,-1.0
5.5,0.3,0.0,5.5,0.4,0,D,B,-1.7,-1.0
6.0,0.1,0.0,5.2,0.4,0,D,D,-1.7,-1.0
7.0,0.0,0.0,4.8,0.4,0,D,D,-1.7,-1.0
8.0,0.0,0.0,4.6,0.4,0,D,D,-1.7,-1.0
9.0,0.0,0.0,4.5,0.4,0,D,D,-1.7,-1.0
10.0,0.0,0.0,4.4,0.4,0,D,D,-1.7,-1.0
```

Quan hệ làn: B nối thẳng sang D; B nối thẳng sang C; A kề bên trái B; C nằm trong giao lộ; D nằm trong giao lộ.

## CI-3988d63c-1

Khoảng nên xem trước 1.8–4.8 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,8.7,8.2,17.9,-3.4,5,A,-,0.0,0.0
0.5,8.7,8.1,16.6,-3.4,3,A,D,0.1,-0.5
1.0,8.6,8.4,15.6,-3.4,4,B,D,0.2,0.1
1.5,8.2,10.0,13.7,-2.7,5,B,E,0.4,2.1
2.0*,8.0,10.1,9.8,-2.4,1,B,F,0.7,4.0
2.5*,7.8,9.9,7.8,-2.1,1,B,C,1.0,4.4
3.0*,7.6,9.3,8.0,-1.8,1,C,C,1.3,4.0
3.5*,7.7,8.3,8.0,-1.5,3,C,C,1.7,3.9
4.0*,7.1,7.7,7.5,-1.2,3,C,C,1.9,4.0
4.5*,6.5,7.1,7.2,-1.0,2,C,C,2.1,4.0
5.0,6.1,6.4,7.2,-0.9,7,C,C,2.3,4.0
5.5,5.4,5.4,7.1,-0.7,1,C,C,2.4,4.0
6.0,4.5,4.8,7.1,-0.7,3,C,C,2.4,4.0
6.5,3.7,4.0,6.9,-0.7,2,C,C,2.4,4.0
7.0,3.1,3.3,6.9,-0.7,2,C,C,2.5,4.0
7.5,3.0,2.4,7.2,-0.6,2,C,C,2.7,4.0
8.0,2.8,2.0,7.5,-0.6,2,C,C,2.7,4.0
9.0,2.1,2.0,7.6,-0.7,1,C,C,2.7,3.9
10.0,1.0,1.9,7.1,-0.6,1,C,C,2.9,3.9
```

Quan hệ làn: A nối thẳng sang B; F kề bên trái A; C kề bên trái B; D nối thẳng sang A; E kề bên trái D; E nối thẳng sang F; F nối thẳng sang C.

## CI-3993e3ab-1

Khoảng nên xem trước 3.7–6.7 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,16.0,17.3,35.5,-2.3,1,A,F,0.0,0.0
1.0,16.0,18.4,33.3,-2.4,1,B,F,-0.1,-0.0
1.5,16.0,19.5,31.9,-2.5,0,B,F,0.0,-0.1
2.0,16.1,19.2,30.6,-2.4,0,B,F,0.2,-0.1
2.5,16.1,18.2,29.6,-2.5,0,B,G,0.1,-0.1
3.0,16.0,17.7,28.7,-2.7,1,C,G,-0.1,-0.0
3.5,15.9,17.6,27.9,-2.7,0,C,G,-0.3,0.1
4.0*,16.0,17.3,27.4,-2.5,2,D,G,-0.4,0.2
4.5*,15.9,16.9,26.8,-2.2,2,D,G,-0.5,0.2
5.0*,15.8,16.6,26.3,-1.8,3,D,H,-0.6,0.2
5.5*,15.6,16.4,25.8,-1.4,3,D,H,-0.6,0.0
6.0*,15.5,16.3,25.4,-1.1,2,D,I,-0.6,-0.3
6.5*,15.3,16.1,25.0,-0.8,2,D,I,-0.6,-0.7
7.0,15.0,15.9,24.6,-0.7,1,D,I,-0.7,-1.2
7.5,15.1,15.7,24.2,-0.5,1,E,D,-0.7,-1.6
8.0,15.1,15.5,23.9,-0.4,1,E,D,-0.6,-2.0
8.5,15.1,15.4,23.7,-0.3,0,E,D,-0.6,-2.2
9.0,15.1,15.3,23.6,-0.4,0,E,D,-0.8,-2.4
9.5,15.1,15.0,23.7,-0.6,0,E,E,-1.0,-2.5
10.0,15.0,14.7,23.7,-0.5,0,E,E,-0.9,-2.6
```

Quan hệ làn: A nối thẳng sang B; F kề bên trái A; B nối thẳng sang C; G kề bên trái B; C nối thẳng sang D; H kề bên trái C; C nằm trong giao lộ; D nối thẳng sang E; I kề bên trái D; F nối thẳng sang G; G nối thẳng sang H; H nối thẳng sang I; H nằm trong giao lộ.

## CI-3a083e3c-1

Khoảng nên xem trước 8.0–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,11.1,10.6,14.2,-1.3,1,A,I,0.0,0.0
1.0,11.0,11.0,14.4,-1.2,0,B,A,-0.0,-0.1
2.0,10.9,11.4,14.1,-1.2,0,B,B,-0.1,-0.2
3.0,10.8,11.4,13.6,-1.4,1,B,B,-0.3,-0.3
4.0,11.0,11.5,13.1,-1.5,0,C,B,-0.4,-0.3
5.0,11.4,11.6,12.9,-1.7,1,D,B,0.4,-0.3
5.5,11.7,11.5,13.1,-1.8,1,E,C,0.3,-0.3
6.0,12.0,11.2,13.5,-2.0,1,E,C,0.1,-0.4
6.5,12.3,11.1,14.1,-2.2,0,F,D,-0.1,-0.4
7.0,12.4,11.4,14.6,-2.4,0,F,D,-0.4,-0.4
7.5,12.3,11.6,15.1,-2.4,2,F,D,-0.7,-0.4
8.0*,12.5,11.4,15.7,-2.3,3,F,J,-0.9,-0.4
8.5*,12.6,11.6,16.2,-2.1,3,G,J,-1.0,-0.5
9.0*,12.6,11.6,16.6,-1.9,3,G,J,-0.6,-0.6
9.5*,12.5,11.8,16.8,-1.6,3,G,J,-0.6,-0.9
10.0*,12.2,12.0,16.8,-1.3,3,H,K,-0.8,-1.2
10.5*,11.6,12.1,16.6,-1.1,3,H,K,-0.9,-0.9
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; B nối thẳng sang C; C nối thẳng sang D; C nằm trong giao lộ; D nối thẳng sang J; E nối thẳng sang F; D kề bên trái E; F nối thẳng sang G; J kề bên trái F; G nằm trong giao lộ; H nằm trong giao lộ; I nối thẳng sang A; J nối thẳng sang K; K nằm trong giao lộ.

## CI-3a0c60c1-1

Khoảng nên xem trước 8.8–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,10.2,7.2,-16.3,4.0,2,A,L,0.0,0.0
1.0,10.2,6.0,-13.2,3.7,8,B,M,-0.1,0.0
2.0,9.0,5.7,-9.6,3.6,7,C,M,-0.0,0.1
3.0,10.2,5.8,-5.2,3.7,4,D,N,0.1,0.2
4.0,10.9,6.8,-1.0,3.6,5,E,N,0.3,0.2
5.0,10.9,7.4,-0.0,3.8,2,E,N,0.3,0.0
6.0,10.9,7.9,0.0,3.8,3,E,N,0.2,-0.1
6.5,11.2,7.7,0.0,3.6,3,E,N,0.1,-0.0
7.0,11.0,7.7,0.0,3.5,2,F,N,0.1,0.0
7.5,10.7,8.2,1.1,3.5,0,G,N,0.2,0.1
8.0,10.5,8.4,2.4,3.5,1,G,O,0.2,0.1
8.5,10.6,8.3,3.8,3.2,5,H,O,0.1,0.1
9.0*,10.6,8.2,5.2,2.7,5,H,O,-0.0,0.1
9.5*,10.7,8.0,6.7,2.3,5,I,P,0.0,0.3
10.0*,10.7,7.8,8.0,1.9,4,J,P,0.0,0.6
10.5*,10.4,7.8,9.2,1.6,4,K,Q,0.1,0.9
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; E nối thẳng sang G; E nằm trong giao lộ; F nối thẳng sang G; F nằm trong giao lộ; G nối thẳng sang H; H nối thẳng sang I; I nối thẳng sang J; J nối thẳng sang K; L nối thẳng sang M; C kề bên trái L; M nối thẳng sang N; D kề bên trái M; N nối thẳng sang O; E kề bên trái N; N nằm trong giao lộ; O nối thẳng sang P; G kề bên trái O; P nối thẳng sang Q; H kề bên trái P; I kề bên trái Q.

## CI-3a1c85df-1

Khoảng nên xem trước 0.0–2.3 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0*,7.1,6.8,14.0,-2.6,4,A,D,0.0,0.0
0.5*,7.4,7.0,13.9,-2.3,15,A,D,-0.0,-0.0
1.0*,7.7,7.3,14.3,-1.5,2,A,D,-0.0,-0.1
1.5*,7.8,7.5,14.2,-1.8,9,B,D,-0.1,-0.2
2.0*,8.0,7.7,13.6,-2.5,10,B,D,-0.1,-0.2
2.5,8.2,7.9,13.9,-2.8,1,B,D,-0.1,-0.2
3.0,8.4,8.1,15.0,-2.9,1,B,D,-0.2,-0.6
3.5,8.6,7.3,16.4,-3.0,2,B,D,-0.2,-1.3
4.0,8.8,7.8,16.0,-3.0,0,B,E,-0.3,-0.9
4.5,8.9,8.5,15.7,-3.0,0,B,E,-0.3,-0.2
5.0,8.9,9.0,16.1,-3.0,0,B,E,-0.4,-0.1
6.0,8.9,9.3,17.1,-3.1,1,B,E,-0.5,0.0
7.0,8.4,9.4,16.0,-2.9,1,B,E,-0.6,-0.1
8.0,7.9,9.4,14.2,-3.2,0,C,E,-0.8,-0.1
9.0,7.7,8.8,11.9,-3.2,0,C,E,-0.7,-0.5
10.0,7.3,9.3,10.6,-3.2,0,C,F,-0.6,-0.2
```

Quan hệ làn: A nối thẳng sang B; D kề bên trái A; A nằm trong giao lộ; B nối thẳng sang C; E kề bên trái B; F kề bên trái C; D nối thẳng sang E; D nằm trong giao lộ; E nối thẳng sang F.

## CI-3a1e9482-1

Khoảng nên xem trước 7.9–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,1.5,2.7,-7.5,-4.4,2,A,H,0.0,0.0
1.0,4.3,4.3,-7.6,-4.5,3,A,H,-0.1,0.0
2.0,6.9,5.3,-6.6,-4.5,2,B,H,-0.1,-0.0
3.0,9.7,5.9,-3.5,-4.5,1,B,H,-0.0,-0.1
4.0,11.4,6.9,-0.0,-4.4,1,B,H,-0.1,-0.2
5.0,13.6,7.6,0.0,-4.3,1,C,I,-0.0,-0.2
5.5,14.2,7.9,0.4,-4.2,1,C,I,0.1,-0.2
6.0,14.7,8.2,3.7,-4.0,2,D,I,0.2,-0.2
6.5,15.2,8.5,7.1,-3.8,2,D,I,0.5,-0.3
7.0,15.8,8.9,10.3,-3.6,3,E,J,0.7,-0.3
7.5,16.0,9.4,13.4,-3.4,3,E,J,0.9,-0.4
8.0*,17.1,10.0,16.7,-3.1,3,F,K,1.1,-0.4
8.5*,16.8,10.5,20.0,-2.7,3,F,K,1.4,-0.3
9.0*,17.0,10.9,23.3,-2.2,3,G,K,1.7,-0.3
9.5*,17.7,11.2,26.6,-1.5,3,G,L,2.2,-0.4
10.0*,18.3,11.5,29.8,-0.6,3,-,L,2.8,-0.4
10.5*,17.2,11.8,32.4,0.1,3,-,L,3.4,-0.4
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; H kề bên trái B; B nằm trong giao lộ; C nối thẳng sang D; I kề bên trái C; D nối thẳng sang E; J kề bên trái D; E nối thẳng sang F; K kề bên trái E; F nối thẳng sang G; L kề bên trái F; G nằm trong giao lộ; H nối thẳng sang I; H nằm trong giao lộ; I nối thẳng sang J; J nối thẳng sang K; K nối thẳng sang L.

## CI-3a67e893-1

Khoảng nên xem trước 1.7–4.7 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,16.4,13.1,34.2,2.6,3,A,H,0.0,0.0
0.5,15.9,13.0,35.3,2.6,1,A,I,-0.0,-0.0
1.0,15.2,12.9,36.5,2.7,1,B,J,-0.0,0.1
1.5,14.2,12.9,37.4,2.7,1,C,J,-0.1,0.1
2.0*,13.4,12.8,37.8,2.6,1,C,K,-0.3,0.2
2.5*,12.5,12.8,38.1,2.2,1,D,K,-0.6,0.2
3.0*,11.7,12.7,37.9,1.8,1,E,L,-1.0,0.2
3.5*,10.8,12.6,37.0,1.4,0,E,L,-1.4,0.2
4.0*,9.8,12.7,35.8,1.0,0,F,M,-1.8,0.1
4.5*,8.9,12.4,34.3,0.6,1,F,N,-2.2,0.0
5.0,8.2,12.0,32.4,0.2,1,F,N,-2.7,-0.0
5.5,7.2,11.5,30.2,-0.0,2,G,N,-2.9,-0.1
6.0,6.0,10.8,27.8,-0.2,2,G,O,-3.1,-0.0
6.5,4.9,10.2,25.0,-0.3,0,G,P,-3.3,-0.0
7.0,3.4,9.4,22.1,-0.5,1,G,P,-3.5,0.0
7.5,2.1,8.5,19.0,-0.5,2,G,P,-3.5,0.0
8.0,1.2,7.5,15.8,-0.4,3,G,F,-3.4,0.0
9.0,0.3,4.9,9.9,-0.3,1,G,F,-3.3,-0.1
10.0,0.0,2.2,6.6,-0.3,0,G,G,-3.2,-0.1
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; F nối thẳng sang G; H nối thẳng sang I; I nối thẳng sang J; J nối thẳng sang K; K nối thẳng sang L; L nối thẳng sang M; A kề bên trái L; M nối thẳng sang N; B kề bên trái M; N nối thẳng sang O; C kề bên trái N; O nối thẳng sang P; D kề bên trái O; P nối thẳng sang F; E kề bên trái P.

## CI-3ab6a03b-1

Khoảng nên xem trước 4.2–7.2 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.4,14.9,36.5,-2.8,1,A,O,0.0,0.0
1.0,12.1,14.6,34.1,-2.8,0,B,O,-0.0,0.2
1.5,12.4,14.5,32.8,-2.8,1,C,P,-0.0,0.2
2.0,12.7,14.5,31.9,-2.9,0,C,Q,0.0,0.3
2.5,12.9,14.2,31.2,-2.8,1,D,R,0.0,0.2
3.0,13.1,14.3,30.6,-2.7,0,E,S,0.0,0.1
3.5,13.3,14.2,30.1,-2.7,0,E,T,0.0,0.0
4.0,13.4,14.3,29.5,-2.7,1,E,U,0.1,0.1
4.5*,13.4,14.2,29.0,-2.6,2,F,U,0.2,0.3
5.0*,13.4,14.3,28.6,-2.3,3,G,V,0.5,0.2
5.5*,13.4,14.1,28.4,-1.9,4,H,W,0.9,0.2
6.0*,13.4,13.9,28.2,-1.2,8,I,W,1.3,0.2
6.5*,13.3,13.4,28.0,-0.5,4,J,W,1.7,0.3
7.0*,13.3,13.5,27.9,-0.2,2,J,X,2.1,0.3
7.5,13.4,13.4,27.9,0.2,4,K,Y,2.5,0.2
8.0,13.4,13.4,28.0,0.4,1,L,Z,2.7,0.3
8.5,13.3,13.3,28.7,0.3,3,M,L26,2.9,-0.1
9.0,13.2,13.3,28.7,-0.2,4,M,J,2.9,-0.3
9.5,13.3,13.2,28.2,-0.7,4,M,J,2.9,-0.2
10.0,13.3,12.9,28.5,-1.1,4,N,K,3.0,-0.2
```

Quan hệ làn: A nối thẳng sang B; S kề bên trái A; B nối thẳng sang C; T kề bên trái B; C nối thẳng sang D; U kề bên trái C; D nối thẳng sang E; V kề bên trái D; E nối thẳng sang F; W kề bên trái E; F nối thẳng sang G; X kề bên trái F; G nối thẳng sang H; Y kề bên trái G; L26 kề bên trái I; J nối thẳng sang K; K nối thẳng sang L; L nối thẳng sang M; M nối thẳng sang N; M nằm trong giao lộ; O nối thẳng sang P; O nằm trong giao lộ; P nối thẳng sang Q; Q nối thẳng sang R; R nối thẳng sang S; S nối thẳng sang T; T nối thẳng sang U; U nối thẳng sang V; V nối thẳng sang W; W nối thẳng sang X; W nằm trong giao lộ; X nối thẳng sang Y; Z nối thẳng sang L26; L26 nối thẳng sang J.

## CI-3afb9341-1

Khoảng nên xem trước 0.3–3.3 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,10.8,11.7,27.6,-1.9,6,A,D,0.0,0.0
0.5*,11.0,11.7,30.6,-1.5,5,A,D,0.6,-0.4
1.0*,10.9,11.6,33.2,-2.1,3,B,D,0.5,-0.8
1.5*,10.7,11.6,33.2,-1.8,6,B,D,0.3,-1.1
2.0*,11.3,11.5,31.4,-1.1,8,B,E,0.4,-1.0
2.5*,10.8,11.4,29.9,-0.4,5,B,E,0.4,-1.0
3.0*,10.2,11.2,29.1,-0.2,2,B,E,0.4,-1.5
3.5,10.0,11.0,28.7,-0.3,1,B,E,0.4,-1.2
4.0,10.2,10.9,28.3,-0.5,1,B,F,0.4,-0.6
4.5,9.5,10.8,27.8,-0.5,1,B,F,0.4,-1.0
5.0,9.5,10.6,26.0,-0.4,1,B,B,0.3,-1.8
5.5,9.7,10.2,24.8,-0.4,1,B,B,0.2,-2.6
6.0,9.7,9.5,24.9,-0.3,1,B,B,0.2,-2.7
7.0,9.3,8.8,25.4,-0.3,0,B,B,0.2,-2.4
8.0,9.1,8.3,26.4,-0.2,2,B,B,0.3,-2.5
9.0,6.8,7.9,26.1,-0.3,1,C,B,0.3,-2.7
10.0,4.2,7.2,23.6,-0.3,2,C,B,0.3,-2.8
```

Quan hệ làn: A nối thẳng sang B; E kề bên trái A; F kề bên trái B; D nối thẳng sang E; E nối thẳng sang F.

## CI-3b0b0dce-1

Khoảng nên xem trước 8.3–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,13.2,15.5,75.2,3.9,0,A,H,0.0,0.0
1.0,13.4,15.6,73.2,3.8,0,B,H,0.1,-0.6
2.0,14.1,15.9,71.2,3.5,1,C,H,-0.1,-1.3
3.0,13.8,16.2,68.9,3.2,2,C,I,0.0,-1.5
4.0,13.6,16.4,66.2,2.7,3,D,J,0.2,-1.6
5.0,13.4,16.4,63.3,2.8,0,E,K,0.2,-1.5
5.5,13.3,16.4,61.8,2.7,1,E,K,0.1,-1.4
6.0,13.2,16.3,60.3,2.7,1,F,L,-0.0,-1.4
6.5,13.0,16.5,58.7,2.7,2,G,M,-0.4,-1.4
7.0,13.0,16.3,57.2,2.8,2,G,M,-0.5,-1.2
7.5,12.9,16.4,55.4,2.5,3,G,M,-0.5,-1.1
8.0,13.0,16.2,53.5,2.3,3,G,N,-0.4,-0.6
8.5*,13.0,15.9,51.8,2.2,3,G,O,-0.4,-0.0
9.0*,12.7,16.3,49.9,2.0,3,G,O,-0.3,-0.1
9.5*,12.5,16.5,47.7,1.8,3,G,O,-0.2,-0.1
10.0*,12.4,16.6,45.4,1.6,3,-,P,-0.2,-0.3
10.5*,12.2,16.5,43.7,1.4,3,-,Q,-0.2,-0.8
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; C nối thẳng sang E; C nằm trong giao lộ; D nối thẳng sang E; D nằm trong giao lộ; E nối thẳng sang F; H nối thẳng sang I; I nối thẳng sang J; K nối thẳng sang L; A kề bên trái K; L nối thẳng sang M; B kề bên trái L; M nối thẳng sang O; C kề bên trái M; M nằm trong giao lộ; N nối thẳng sang O; D kề bên trái N; N nằm trong giao lộ; E kề bên trái O; P nối thẳng sang Q; G kề bên trái Q.

## CI-3b60b3bb-1

Khoảng nên xem trước 0.0–2.2 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0*,12.8,9.5,19.9,2.3,6,A,G,0.0,0.0
0.5*,12.8,9.4,21.1,1.7,7,A,G,-0.0,-0.2
1.0*,13.0,9.4,22.7,1.4,1,A,G,-0.0,0.0
1.5*,13.2,9.7,24.8,1.3,1,B,H,0.0,0.6
2.0*,13.2,10.1,25.7,1.1,2,B,H,0.0,1.0
2.5,13.5,10.6,25.9,0.9,1,B,H,-0.0,1.7
3.0,13.8,11.1,26.8,0.7,0,C,A,-0.0,2.4
3.5,14.0,11.6,28.4,0.6,0,C,A,-0.0,2.5
4.0,14.1,11.7,29.6,0.5,0,C,B,-0.1,2.6
4.5,14.1,12.2,30.5,0.4,1,C,B,-0.1,2.8
5.0,14.3,12.7,31.3,0.5,1,C,B,-0.1,3.0
6.0,13.9,12.9,32.8,0.5,0,D,C,-0.2,3.3
7.0,13.3,12.9,33.5,0.3,0,D,C,-0.3,3.4
8.0,13.1,13.1,33.7,0.3,0,E,D,-0.4,3.3
9.0,14.0,13.3,34.4,0.2,0,F,D,-0.4,3.2
10.0,15.0,14.2,34.9,0.1,4,F,E,-0.2,3.2
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; D nối thẳng sang E; E nối thẳng sang F; E nằm trong giao lộ; G nối thẳng sang H; A kề bên trái H.

## CI-3b60b3bb-2

Khoảng nên xem trước 8.9–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,8.2,12.8,56.1,-5.3,9,A,F,0.0,0.0
1.0,8.1,13.0,52.2,-4.6,9,B,F,0.7,-0.0
2.0,9.5,13.2,48.1,-4.0,7,B,G,1.3,0.0
3.0,9.7,13.8,44.1,-3.5,4,B,H,1.6,-0.0
4.0,9.2,14.1,39.5,-3.3,2,C,H,1.7,-0.1
5.0,9.7,14.3,34.9,-3.2,1,C,H,1.7,-0.1
6.0,10.8,13.9,31.4,-3.2,1,C,I,1.7,-0.2
6.5,11.4,13.4,30.2,-3.1,1,D,I,1.8,-0.3
7.0,12.0,13.3,29.3,-3.0,1,D,I,2.0,-0.3
7.5,12.5,13.6,28.7,-3.0,0,D,J,2.3,-0.4
8.0,13.0,13.1,28.6,-3.1,1,D,J,2.5,-0.4
8.5,13.5,12.9,28.5,-3.2,1,E,J,2.4,-0.4
9.0*,14.1,14.0,28.5,-2.9,3,E,K,2.4,-0.4
9.5*,14.5,15.0,28.3,-2.5,3,E,K,2.4,-0.4
10.0*,14.8,15.0,28.1,-2.0,3,E,K,2.3,-0.2
10.5*,14.9,15.0,27.7,-1.6,4,E,L,2.3,0.0
```

Quan hệ làn: B nối thẳng sang C; I kề bên trái B; C nối thẳng sang D; J kề bên trái C; C nằm trong giao lộ; D nối thẳng sang E; K kề bên trái D; L kề bên trái E; F nối thẳng sang G; G nối thẳng sang H; G nằm trong giao lộ; H nối thẳng sang I; I nối thẳng sang J; J nối thẳng sang K; J nằm trong giao lộ; K nối thẳng sang L.

## CI-3b60c0ab-1

Khoảng nên xem trước 1.7–4.7 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,10.8,6.3,-0.0,4.2,9,A,I,0.0,0.0
0.5,11.2,5.6,0.0,4.0,2,A,I,-0.1,-0.0
1.0,11.3,5.3,0.0,3.6,3,A,I,-0.1,0.0
1.5,11.3,6.0,1.7,3.4,2,A,I,-0.2,0.2
2.0*,11.3,7.0,3.8,3.1,3,A,I,-0.4,0.3
2.5*,11.0,8.0,5.4,2.6,4,A,I,-0.7,0.4
3.0*,10.7,8.3,6.8,2.0,7,A,I,-1.0,0.5
3.5*,10.2,8.5,7.8,1.2,8,A,I,-1.4,0.6
4.0*,9.6,8.5,8.2,0.3,9,B,I,-1.7,0.8
4.5*,8.8,9.0,8.0,-0.6,11,C,I,-2.1,1.2
5.0,7.9,9.6,7.3,-1.4,10,D,J,-2.2,1.6
5.5,7.3,9.7,6.6,-2.0,6,E,C,-2.4,2.1
6.0,7.2,9.0,6.0,-2.7,5,F,C,-2.7,2.8
6.5,6.8,8.1,5.2,-3.1,5,G,K,-3.0,3.4
7.0,6.3,8.1,4.2,-3.5,6,G,L,-3.2,3.6
7.5,6.3,7.9,3.2,-4.1,12,H,L,-3.5,3.7
8.0,5.9,7.7,1.8,-5.2,21,H,M,-3.9,3.8
9.0,6.0,6.7,0.0,-8.7,42,H,N,-4.6,4.6
10.0,6.2,6.2,-0.0,-13.9,62,H,N,-5.0,6.1
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; C nối thẳng sang K; D nối thẳng sang E; C kề bên trái D; E nối thẳng sang F; K kề bên trái E; F nối thẳng sang G; L kề bên trái F; G nối thẳng sang H; M kề bên trái G; I nối thẳng sang J; A kề bên trái I; J nối thẳng sang D; B kề bên trái J; K nối thẳng sang L; L nối thẳng sang M; M nối thẳng sang N; N nằm trong giao lộ.

## CI-3b60c0ab-2

Khoảng nên xem trước 4.0–7.0 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,6.3,4.7,23.3,-3.5,9,A,H,0.0,0.0
1.0,5.3,9.9,19.3,-3.4,2,A,H,0.0,0.0
1.5,6.0,10.4,17.3,-3.2,1,A,H,0.2,-0.1
2.0,7.0,10.7,15.6,-3.1,1,A,I,0.3,-0.1
2.5,8.0,11.0,14.0,-3.0,0,A,I,0.4,-0.2
3.0,8.3,11.1,12.5,-2.9,1,A,J,0.5,-0.3
3.5,8.5,11.0,11.2,-2.8,2,A,J,0.6,-0.3
4.0*,8.5,10.9,10.0,-2.6,3,A,J,0.8,-0.3
4.5*,9.0,10.5,9.3,-2.2,5,A,J,1.2,-0.4
5.0*,9.6,9.5,9.1,-1.7,6,B,J,1.6,-0.4
5.5*,9.7,8.9,9.2,-1.2,7,C,J,2.1,-0.4
6.0*,9.0,8.6,9.3,-0.6,8,C,J,2.8,-0.4
6.5*,8.1,8.2,9.3,-0.0,7,D,K,3.4,-0.4
7.0*,8.1,7.8,9.4,0.3,5,E,K,3.6,-0.4
7.5,7.9,7.3,9.7,0.5,4,E,C,3.7,-0.4
8.0,7.7,7.0,10.1,0.6,3,F,C,3.8,-0.4
8.5,7.2,6.9,10.2,0.8,0,G,D,4.0,-0.4
9.0,6.7,6.7,10.4,1.2,3,G,E,4.6,-0.4
9.5,6.3,6.4,10.5,2.1,12,G,E,5.3,-0.5
10.0,6.2,6.2,10.4,3.6,23,G,F,6.1,-0.6
```

Quan hệ làn: A nối thẳng sang B; J kề bên trái A; K kề bên trái B; C nối thẳng sang D; D nối thẳng sang E; E nối thẳng sang F; F nối thẳng sang G; G nằm trong giao lộ; H nối thẳng sang I; I nối thẳng sang J; I nằm trong giao lộ; J nối thẳng sang K; K nối thẳng sang C.

## CI-3b6cc86b-1

Khoảng nên xem trước 2.9–5.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.3,8.3,-0.1,3.4,0,A,H,0.0,0.0
0.5,11.7,9.0,-0.0,3.4,0,A,H,-0.0,-0.0
1.0,12.1,9.2,-0.0,3.4,0,A,H,-0.0,-0.1
1.5,12.6,9.7,-0.0,3.4,0,A,H,-0.1,-0.1
2.0,13.3,10.3,0.0,3.3,0,B,I,-0.1,-0.0
2.5,13.7,10.2,0.0,3.3,1,B,I,-0.1,-0.0
3.0*,14.1,10.0,0.0,3.2,2,B,I,-0.1,-0.0
3.5*,14.5,10.5,1.6,2.8,4,C,I,-0.1,0.1
4.0*,14.8,11.0,3.3,2.2,5,C,J,-0.1,0.4
4.5*,15.2,12.2,4.6,1.5,5,C,J,-0.1,0.9
5.0*,15.3,13.4,5.6,0.8,5,D,J,-0.1,1.5
5.5*,15.5,14.4,6.2,0.2,4,E,D,-0.2,2.1
6.0,15.4,15.4,6.3,-0.2,3,E,E,-0.2,2.7
6.5,15.4,16.2,6.1,-0.4,1,E,E,-0.2,3.2
7.0,15.4,16.4,5.8,-0.5,0,F,E,-0.2,3.5
7.5,15.4,16.0,5.5,-0.5,0,F,F,-0.2,3.9
8.0,15.5,15.8,5.2,-0.5,0,F,F,-0.2,3.9
8.5,15.4,16.0,4.9,-0.4,0,F,F,-0.1,3.9
9.0,15.5,15.9,4.8,-0.4,0,F,F,-0.1,3.9
10.0,14.5,15.8,3.9,-0.3,0,G,G,-0.1,3.8
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; B nối thẳng sang C; C nối thẳng sang D; C nối thẳng sang E; D nằm trong giao lộ; E nối thẳng sang F; E nằm trong giao lộ; F nối thẳng sang G; H nối thẳng sang I; A kề bên trái H; H nằm trong giao lộ; I nối thẳng sang J; B kề bên trái I; C kề bên trái J.
