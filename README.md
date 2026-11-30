# 엑스나루 공식 자료실

엑스나루(Xnaru) 쉬운설치에 확장 자료를 제공하는 공식 자료실입니다. 자료 목록과 상세 정보, 배포 ZIP은 [엑스나루 공식 자료실](https://dl.xnaru.c01.kr/)에서 제공합니다.

[자료 등록 신청](https://github.com/YJSoft/xe-package-registry/issues/new?template=register-package.yml)은 자료별로 받습니다. 함께 설치해야 하는 자료가 있으면 신청서에 해당 이슈 번호를 적어 주세요. 관리자는 연결된 신규 자료를 하나의 PR에 담고, 각 이슈에 해당하는 자료 ID를 `requires`에 반영합니다.

등록 자료와 버전은 `packages.json`에서 관리합니다. 커밋 SHA, ZIP 바이트 수와 SHA-256, 설치 트리 SHA-256, 지원 환경, 원본 제작자와 라이선스를 기록합니다. 코드 검토 후 등록하고 철회한 버전은 삭제하지 말고 `withdrawn`을 true로 변경하세요. 게시한 버전의 파일은 교체하지 않습니다.

자료 제목을 누르면 `packages/<자료 ID>/`에서 설치 경로, 버전별 지원 환경과 의존성을 확인할 수 있습니다. 현재 배포 버전의 ZIP에 구성요소 루트의 `README.md`가 있으면 같은 페이지에 표시합니다.

로컬 미리보기는 Python 3.10 이상 가상 환경에서 `python -m pip install --require-hashes -r requirements.txt`로 의존성을 설치한 뒤 `python publish.py /tmp/xe-registry-preview`로 생성합니다. 기본 브랜치 반영 후 GitHub Pages 환경의 RSA 키로 목록에 서명합니다. 서명 대상은 봉투의 `payload`를 Base64 디코딩한 UTF-8 바이트이며 알고리즘은 RSA PKCS#1 v1.5/SHA-256입니다. 목록은 21일 후 만료되며 주 2회 다시 게시합니다. `v1/index.json`의 세대 번호는 발행 시각(UTC Unix 초)입니다. 각 상세 JSON과 ZIP은 SHA-256을 파일명으로 사용합니다.

키를 교체할 때는 클라이언트 공개키도 함께 배포해야 합니다. 개인키는 등록 저장소와 공개 파일에 포함하지 않습니다. 복구 시 저장한 개인키와 등록 내역으로 빌드한 뒤 기존 클라이언트로 서명과 ZIP을 확인하세요.

승인한 ZIP 원본은 `archives/<SHA-256>.zip`에 보관합니다. 새 버전을 등록할 때는 원본 저장소의 고정 커밋 ZIP과 출처를 함께 제출하세요. 게시 후에는 원본 서버가 중단되거나 ZIP 압축 방식이 변경되어도 같은 바이트를 배포할 수 있습니다. 등록 도구는 GPL-2.0-or-later이며 각 ZIP은 내부에 포함된 제작자 고지와 라이선스를 따릅니다.

심플스트랩은 원본의 GPLv2 변경 커밋 `1cdcdab80d467b071e6cda8af869ff76b4fe132d`를 기준으로 분리했습니다. 각 ZIP은 XE 설치 폴더에서 바로 풀 수 있도록 원래의 하위 경로를 유지하며, 해당 구성요소의 소스와 원본 LICENSE를 함께 제공합니다. 같은 커밋이 있는 로컬 저장소에서 `python3 pack_component.py /path/to/xe-simplestrap simplestrap 3.0 layout.zip`으로 등록된 ZIP을 재현할 수 있습니다. [원본 저장소](https://github.com/wincomi/xe-simplestrap)

심플스트랩 회원 스킨 2.0.1부터는 YJSoft 포크에서 PHP 호환성을 수정해 배포합니다. 기존 2.0 배포본의 원본 저장소는 해당 버전의 `source_repo`에 기록합니다. [회원 스킨 포크](https://github.com/YJSoft/xe-simplestrap)

자료별 PNG는 `thumbnails/`에 두고 `packages.json`의 `thumbnail`에 파일명을 등록합니다. 초기 섬네일은 XE에 포함된 XEIcon 글리프와 단색 배경으로 만들었습니다. [XEIcon](https://github.com/xpressengine/XEIcon)

스킨과 구성요소 ZIP을 지원하는 클라이언트는 `v1/index-v2.json`을 읽습니다. `v1/index.json`은 기존 클라이언트가 설치할 수 있는 자료를 계속 제공합니다.

함께 설치해야 할 자료는 `requires`에 자료 ID 목록으로 지정합니다. 게시 전에 누락된 자료와 순환 참조를 검사합니다.

게시판 스킨과 모바일 자료를 지원하는 클라이언트는 `v1/index-v3.json`을 사용합니다. 이전 목록에는 해당 클라이언트가 설치할 수 있는 자료와 의존 자료만 게시합니다.

XE Patches 레이아웃과 게시판·회원·커뮤니케이션 스킨은 PC용과 모바일용 설치 경로가 달라 각각 등록했습니다. 모바일 자료를 선택하면 해당 PC 자료도 함께 설치됩니다. 커뮤니케이션 스킨은 회원 스킨을 사용하며 세 스킨 모두 PC 레이아웃의 스타일을 사용합니다. 각 ZIP에는 원본 LICENSE와 NOTICE가 들어 있습니다.

XE 계정 OAuth 로그인은 Composer 2.8.8로 원본 커밋의 `composer.lock`을 설치해 라이브러리도 함께 배포합니다. ZIP은 `python3 pack_component.py /path/to/xe-module-xepatchauth xepatchauth 1.0.0 xepatchauth.zip`으로 재현할 수 있습니다. 고정된 JWT 라이브러리의 PHP 요구 버전은 8.4~8.6입니다. 서버 설정과 개인키는 운영자가 따로 준비합니다. [원본 설치 안내](https://github.com/YJSoft/xe-module-xepatchauth#설치)

에디터 스킨은 `v1/index-v4.json`에 게시하며 `modules/editor/skins/` 아래에 설치합니다. 기존 클라이언트는 계속 해당 버전의 목록을 사용합니다.

카페XE와 업글타일 XE판은 가상사이트 관리와 `v1/index-v5.json`을 지원하는 XE 코어 master에서 설치할 수 있습니다. 카페XE를 선택하면 레이아웃 4종, 위젯 5종, 로그인·언어 선택 위젯 스킨 4종을 함께 설치합니다. 기존 확장 1.0.0 ZIP으로 설치한 원본 파일도 인식합니다. [카페XE 확장 1.0.0](https://github.com/YJSoft/xe-cafe-dependencies/tree/v1.0.0)

업글타일에는 기본 스킨에서 쓰는 게시글 분류·태그 목록 위젯을 연결했습니다. 업글타일을 이미 설치한 사이트에서도 쉬운설치 상세 화면에서 의존 자료를 추가할 수 있습니다. [업글타일용 XE 위젯 1.0.0](https://github.com/YJSoft/xe-upgletyle-dependencies/tree/v1.0.0)

자료의 `min_catalog`에는 설치에 필요한 최소 목록 버전을 지정할 수 있습니다. 새 설치 경로와 의존 자료를 모두 지원하는 클라이언트에 해당 자료를 게시합니다.

업글타일 스킨은 `v1/index-v6.json`에 게시하며 `modules/upgletyle/skins/`(모바일은 `modules/upgletyle/m.skins/`) 아래에 설치합니다. 업글타일에 동봉된 스킨 이름은 다른 자료가 쓸 수 없고, 업글타일 스킨은 업글타일을 함께 설치합니다. [Daybook](https://github.com/YJSoft/xe-theme-daybook)

Noticeboard 레이아웃은 게시판 스킨과 함께 설치되며 카페XE의 개별 카페 레이아웃으로도 쓸 수 있습니다. 게시판 스킨의 양식은 XEDITION(LGPL 2.0)을 바탕으로 했습니다. [Noticeboard](https://github.com/YJSoft/xe-theme-noticeboard)
