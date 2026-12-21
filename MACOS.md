# Настройка на macOS

> На Mac эту схему не тестировали. Команды приведены для Terminal с zsh. Проверьте каждый шаг на вашей версии macOS. Начните с облачного раннера.

## Установка и вход

Проверьте git --version и python3 --version. Если нет Git, выполните xcode-select --install и завершите установку в окне системы. Установите Python 3.11 или новее с python.org. Для GitHub CLI используйте cli.github.com. Первую команду выполните только при установленном Homebrew, если нужны Python и gh. После установки из других источников начните с проверки версии.

~~~
brew install python gh
python3 --version
gh auth login --hostname github.com --web --git-protocol https
gh auth setup-git
gh auth status
git clone https://github.com/drkhisa/github-team-kit.git "$HOME/TeamKit"
cd "$HOME/TeamKit"
python3 -B -m unittest test_kit test_wizard
~~~

## Проект и чаты

Откройте папку проекта в Codex и попросите выполнить BOOTSTRAP.md по ссылке на комплект. Если выполняете вручную, выберите одну команду ниже. Первая создаёт локальный проект, вторая добавляет комплект в чистую рабочую копию на новой ветке. Для нового приватного проекта выполните только третью команду, подставив свободное имя вместо NAME.

~~~
python3 wizard.py "$HOME/Demo" --mode local --project "Демо"
python3 wizard.py "$HOME/Work/App" --mode existing --project "Сервис"
python3 wizard.py "$HOME/Demo" --mode github --name NAME --project "Демо"
~~~

Для доступа ChatGPT к проекту см. раздел 06. Вставьте сообщение мастера в чат аудитора. Для приёмника замените OWNER/REPO и LOGIN. Остановка через Control+C. Скрипты .cmd на Mac не нужны. Для очереди проверьте command -v codex и codex queue --help. Без поддержки --thread и --message используйте журнал.

~~~
python3 events.py OWNER/REPO --author LOGIN --watch
~~~

## Если нужен собственный Mac

Для облачных проверок оставьте ubuntu-latest или выберите подходящий macOS-образ GitHub и проверьте стоимость. Для собственного раннера выделите изолированный Mac и доверенный приватный репозиторий. Откройте Settings → Actions → Runners → New self-hosted runner → macOS. Выберите ARM64 для Apple Silicon или x64 для Intel. Выполните команды регистрации из GitHub и добавьте метку team-isolated.

В каталоге официального раннера запустите ./run.sh и проверьте Idle. Для фоновой работы остановите процесс и используйте ./svc.sh install, ./svc.sh start и ./svc.sh status. Отключение через ./svc.sh stop и ./svc.sh uninstall. Не запускайте одновременно интерактивный процесс и службу.

Для ручной проверки скопируйте optional/team-macos.yml в .github/workflows/ на проверенной ветке. Нужен team_ci/check.py и python3 в PATH раннера. Сверьте ветку main и метки. После принятия файла запустите Isolated macOS check из Actions. Не подключайте свой раннер к чужим PR.

[Python для macOS](https://www.python.org/downloads/macos/) • [GitHub CLI](https://cli.github.com/) • [Регистрация](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/add-runners) • [Служба](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/configure-the-application)
