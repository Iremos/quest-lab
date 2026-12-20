# Hugging Face Space 배포

1. https://huggingface.co/new-space 에서 Space 생성
   - Owner: Iremos, Space name: **quest-lab** (README의 데모 링크가 이 이름을 가리킴)
   - SDK: **Gradio**, 하드웨어: CPU basic (무료). GPU 필요 없음
2. 업로드 폴더 만들기: 저장소 루트에서 `./deploy/hf-space/build.sh` → `space_build/`
3. 올리기 (둘 중 하나)
   - 웹: Space의 Files 탭 → Upload files → `space_build/` 안의 파일·폴더 전부 끌어다 놓기
   - CLI: `huggingface-cli upload Iremos/quest-lab space_build . --repo-type space`
4. 빌드가 끝나면 `https://huggingface.co/spaces/Iremos/quest-lab` 에서 확인
   - 첫 화면이 안 뜨면 Logs 탭에서 에러 확인. 로컬 확인: `cd space_build && python app.py`
