# 외부에서도 접속 가능하게 배포하기 (무료)

목표: 병원 밖에서도 `https://xxxx.onrender.com` 같은 주소로 언제든 접속. 완전 무료로 가능하지만,
아래 두 서비스에 각각 회원가입이 필요합니다 (이메일 인증 정도만 필요, 신용카드 불필요).

- **Neon** (neon.tech): 데이터(직원/급여/환자 등)가 실제로 저장되는 곳. 무료 요금제가 영구적이고 안전합니다.
- **Render** (render.com): 이 프로그램(웹앱) 자체를 24시간 켜두는 곳. 무료지만 15분간 아무도 안 쓰면
  잠들었다가, 다음 접속 때 첫 화면이 뜨는 데 최대 1분 정도 걸릴 수 있습니다. (데이터는 Neon에 있으니
  Render가 잠들어도 데이터는 안전합니다.)

회원가입까지는 대감마님이 직접 해주셔야 하고 (이메일 인증 때문에), 그 다음 설정 단계는 화면 그대로
따라하시면 됩니다. 막히는 부분 있으면 캡처해서 보여주세요.

---

## 1단계. Neon에서 무료 데이터베이스 만들기

1. https://neon.tech 접속 → 회원가입 (구글 계정으로 가능)
2. 새 프로젝트(Project) 생성 (이름은 아무거나, 예: standard-dental)
3. 생성되면 대시보드에 **Connection string**이 보입니다. `postgresql://...` 로 시작하는 긴 문자열을
   복사해서 메모장 같은 곳에 잠깐 붙여넣어 두세요. (Render 설정할 때 필요합니다)

## 2단계. GitHub에 파일 업로드하기 (git 명령어 필요 없음)

1. https://github.com 접속 → 회원가입
2. 오른쪽 위 **+** 버튼 → **New repository** 클릭
3. 이름 입력 (예: dental-ecount), Public 선택 후 **Create repository**
4. 만들어진 빈 저장소 페이지에서 **uploading an existing file** 링크 클릭
5. 압축 풀어둔 dental-ecount 폴더 **안에 있는 파일/폴더들을 전부 선택**해서 그대로 끌어다 놓기
   (dental-ecount 폴더 자체가 아니라, 그 안의 app.py, models.py, templates 폴더 등을 올려야 합니다)
6. 아래 **Commit changes** 버튼 클릭하면 업로드 완료

## 3단계. Render에서 배포하기

1. https://render.com 접속 → 회원가입 (GitHub 계정으로 가입하면 연동이 편합니다)
2. 대시보드에서 **New +** → **Web Service** 클릭
3. 방금 만든 GitHub 저장소(dental-ecount)를 찾아서 **Connect**
4. 설정 화면에서:
   - **Name**: 아무 이름 (예: standard-dental-erp)
   - **Language/Runtime**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app`
   - **Instance Type**: Free 선택
5. 아래 **Environment Variables** 항목에서 **Add Environment Variable**로 다음을 추가:
   | Key | Value |
   |---|---|
   | DATABASE_URL | (1단계에서 복사해둔 Neon connection string 붙여넣기) |
   | SECRET_KEY | 아무 랜덤 영어+숫자 조합 (예: st4ndard-dental-secret-2026) |
   | ADMIN_INITIAL_PASSWORD | 실제로 쓰실 관리자 비밀번호 (admin1234 그대로 쓰지 마세요, 외부에 공개되는 주소라서요) |
6. **Create Web Service** 클릭 → 몇 분 정도 빌드/배포가 진행됩니다 (로그가 주르륵 뜹니다)
7. 완료되면 화면 위쪽에 `https://xxxx.onrender.com` 주소가 생깁니다. 그 주소로 접속해서
   아이디 `admin`, 비밀번호는 위에서 정하신 ADMIN_INITIAL_PASSWORD로 로그인하면 됩니다.

## 이후에 코드가 수정되면

제가 파일을 다시 드리면, 2단계처럼 GitHub 저장소에 새 파일로 다시 업로드(덮어쓰기)해주세요.
Render가 자동으로 변경을 감지해서 몇 분 안에 재배포합니다.

## 알아두실 점

- 무료 Render는 안 쓰면 잠들어서 첫 접속이 느릴 수 있어요. 항상 빠르게 하려면 유료 플랜(월 7~10달러 선)으로 업그레이드하면 됩니다.
- 외부에 공개되는 주소이니 admin 비밀번호는 꼭 바꿔서 쓰시고, 직원 계정 비밀번호도 너무 단순한 걸로는 만들지 말아주세요.
- 지금은 로그인 시도 횟수 제한 같은 보안 기능은 없는 프로토타입 수준입니다. 실제 운영 데이터(환자 개인정보 등)를 본격적으로 다루신다면 추가 보안 점검을 한 번 거치는 걸 권해드려요.
