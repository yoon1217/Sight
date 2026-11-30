# ColorSight XR

색각이상자가 카메라 영상에서 색을 구분하기 쉽도록, 프레임을 실시간으로 다시 칠해 보여주는 소프트웨어의 PC 단계다. 최종 제품 목표는 양안 전체 시야이지만, 이 저장소에서 실행되는 것은 Windows에서의 이미지, 동영상, 웹캠 처리다.

이 프로그램은 색을 정상으로 되돌린다고 말하지 않는다. 의학적 효과를 검사하지 않았고, 색각이상 참가자를 모집하지 않았다. 신호등처럼 안전이 걸린 색을 판단하는 용도로 쓰지 않는다.

저장소 폴더 이름은 `Sights`다. 제품 이름은 ColorSight XR이다.

## 이 단계에서 되는 것

- Protan, deutan, tritan 시뮬레이션 (Machado, Oliveira, Fernandes 2009)
- 같은 세 유형의 Daltonization 보정 (Fidaner, Lin, Ozguven 2005의 오차 재배치)
- 보정 강도 0~100%
- 원본 / 시뮬레이션 / 보정 / 나란히 비교
- 이미지, 로컬 동영상, 웹캠
- 프레임 처리 시간
- JSON 프로필
- 없는 파일, 깨진 이미지, 없는 웹캠에 대한 오류

계수의 출처는 `docs/algorithm_references.md`에 있다. 설계는 `docs/architecture.md`, Quest 문서를 읽고 남긴 한계는 `docs/xr_feasibility.md`, 측정값은 `docs/development_log.md`에 있다.

## 설치

```powershell
cd C:\dev\Sights
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
```

2026-11-30에 이 PC에서 pytest는 **30 passed, 0 failed** 였다.

## 실행

샘플 색상표는 `samples/color_chart.png`다. 다시 만들려면:

```powershell
.\.venv\Scripts\python.exe -m colorsight make-chart --output samples\color_chart.png
```

이미지. `--mode`는 `original`, `simulate`, `correct`, `compare`다.

```powershell
.\.venv\Scripts\python.exe -m colorsight image --input samples\color_chart.png --output output\compare.png --profile samples\profiles\deutan.json --mode compare
```

프로필 없이 직접 지정:

```powershell
.\.venv\Scripts\python.exe -m colorsight video --input clip.avi --output output\clip.avi --type protan --severity 100 --strength 70
```

동영상과 웹캠은 GPU로 받은 프레임을 모두 처리한다. JSON의 `frames_dropped`는 0이고, `frames_written`은 읽은 프레임 수와 같다. GPU를 열 수 없거나 `--cpu`를 주면 CPU로 같은 프레임을 모두 처리한다. 출력이 `.mp4`이면 `mp4v`를 시도하고, 그 인코더가 없으면 MJPG `.avi`로 바꿔 저장한다. 끝난 뒤 JSON의 `output`이 실제 경로다. `keeps_realtime`은 처리 시간 중앙값이 원본 프레임 간격보다 짧은지다.

웹캠:

```powershell
.\.venv\Scripts\python.exe -m colorsight webcam --camera 0 --type deutan --strength 80
```

카메라가 없으면 종료 코드 3이다. 이 개발 PC에는 카메라가 없어서 미리보기 창은 확인하지 못했다. 없는 카메라 처리는 테스트와 이 명령으로 확인했다.

이 모니터에서 자기 정도를 맞추려면:

```powershell
.\.venv\Scripts\python.exe -m colorsight calibrate --output output\self_match.json
```

세 축의 혼동색을 보여 주고, 같으면 `S`, 다르면 `D`다. 맞추는 동안 퍼센트는 숨긴다. 끝나면 1% 단위로 다시 맞추고 보정 강도를 고른 뒤 JSON으로 저장한다. 확인 문항을 두 번 놓치면 저장하지 않는다. 색각 검사가 아니고 진단이 아니다. 저장된 프로필은 `--profile output\self_match.json`으로 웹캠이나 동영상에 넣는다. 한 축만 맞출 때는 `--type deutan`을 준다.

처리 시간만 보려면:

```powershell
.\.venv\Scripts\python.exe -m colorsight benchmark --width 1280 --height 720 --type deutan --strength 80
```

프로필 저장:

```powershell
.\.venv\Scripts\python.exe -m colorsight profile-save --output samples\profiles\custom.json --type tritan --severity 40 --strength 60 --name custom
```

## 웹캠 키

OpenCV 글꼴이 한글을 그리지 못하므로 화면 글자는 ASCII다.

| 키 | 동작 |
| --- | --- |
| q, Esc | 종료 |
| 1 / 2 / 3 | protan / deutan / tritan |
| [ ] | 보정 강도 5%씩 |
| - / = | 시뮬레이션 심각도 5%씩 |
| o / m / c / v | 원본 / 시뮬레이션 / 보정 / 비교 |
| s | `output/webcam_snapshot.png` 저장 |

화면의 `process`는 색 변환 시간이고 `loop`는 캡처와 창 그리기를 포함한 시간이다.

## 프로필

`severity_percent`는 Machado 모델의 심각도다. 0은 변환 없음, 100은 저자들이 공개한 이색형 행렬이다. `strength_percent`는 Fidaner 오차 재배치를 얼마나 더할지의 선호값이다. 둘 다 병원에서 측정한 처방이 아니다. 예시는 `samples/profiles/`에 있다.

## 이 PC의 처리 속도

색 변환만, deutan, 심각도 100, 강도 80, 합성 그라디언트:

- 1280×720: 중앙값 41.3 ms, 초당 약 24 프레임
- 640×480: 중앙값 12.5 ms, 초당 약 80 프레임

720p는 30 fps에 못 미친다. 자세한 조건은 `docs/development_log.md`에 있다.

## 하지 않은 것

- Quest 3 / 3S 빌드, 착용, 지연시간 측정
- 전체 패스스루 화면을 대체할 수 있다는 검증. 공식 문서가 보여주는 것은 카메라 텍스처에 셰이더를 입히는 샘플이다
- Unity 프로젝트 컴파일. `unity/Assets/Shaders/ColorSightTransform.hlsl`은 같은 수식의 초안이고, 컴파일하지 않았다
- 색각이상 사용자 평가
- 이 PC의 웹캠 미리보기. 카메라가 없었다

Unity는 다음 단계에서 필요하다. PC 명령을 실행하는 데는 필요 없다.

셰이더에 넘길 행렬은 여기서 만든다. Quest에서 이 JSON을 실행한 적은 없다.

같은 수식을 이 PC의 OpenGL로 돌릴 수 있다. RTX 3060에서 1280×720 보정은 업로드와 읽기까지 중앙값 4.02 ms였다. Quest에서 잰 시간이 아니다.

```powershell
.\.venv\Scripts\python.exe -m colorsight image --gpu --input samples\color_chart.png --output output\chart_gpu.png --profile samples\profiles\deutan.json
```

```powershell
.\.venv\Scripts\python.exe -m colorsight shader-uniforms --profile samples\profiles\deutan.json --output output\deutan_uniforms.json
```
