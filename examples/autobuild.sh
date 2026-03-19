 #!/bin/bash
function block_for_change
{
  inotifywait -r  -e modify,move,create,delete src
}

while block_for_change; do
  echo Change detected
  skeletonpy src
done
