# Records docs/demo.gif with VHS (https://github.com/charmbracelet/vhs):
#   vhs demo.tape
# Needs Ollama running with llama3.2 and nomic-embed-text pulled.
Output docs/demo.gif
Set FontSize 18
Set Width 1100
Set Height 650
Set TypingSpeed 40ms
Set Theme "Catppuccin Mocha"

Hide
Type "pocket-agent delete demo --yes >/dev/null 2>&1; clear" Enter
Show

Type "pocket-agent new examples/sample-docs --name demo --template manual --yes"
Enter
Sleep 8s

Type `pocket-agent ask demo "How often should I descale the coffee machine?"`
Enter
Sleep 12s

Type `pocket-agent ask demo "What is the capital of Peru?"`
Enter
Sleep 6s
