-- 用語集の各用語に、その用語が出てくるページの一覧を付ける。glossary.qmd の filters から呼ばれる。
-- lecture/ の原稿にある [用語](/glossary.qmd#<名前>) のリンクを数えるので、手で書く必要はない。

local function read(path)
  local file = io.open(path, "r")
  if not file then return nil end
  local text = file:read("a")
  file:close()
  return text
end

-- コードと HTML コメントの中の書き方の例は数えない
local function body(text)
  local kept, fence = {}, nil
  for line in (text:gsub("<!%-%-.-%-%->", "") .. "\n"):gmatch("(.-)\r?\n") do
    local mark = line:match("^%s*(```+)") or line:match("^%s*(~~~+)")
    if fence then
      if mark and mark:sub(1, #fence) == fence then fence = nil end
    elseif mark then
      fence = mark
    else
      kept[#kept + 1] = (line:gsub("`[^`]*`", ""))
    end
  end
  return table.concat(kept, "\n")
end

local function pages_by_term()
  local root = quarto.project.directory or "."
  local ok, names = pcall(pandoc.system.list_directory, root .. "/lecture")
  if not ok then return {} end
  table.sort(names)
  local found = {}
  for _, name in ipairs(names) do
    local text = read(root .. "/lecture/" .. name .. "/index.qmd")
    if text then
      local title = text:match("\ntitle:%s*(.-)%s*\n") or name
      title = title:gsub("^[\"']", ""):gsub("[\"']$", "")
      local seen = {}
      for id in body(text):gmatch("glossary%.qmd#([%w_-]+)") do
        if not seen[id] then
          seen[id] = true
          found[id] = found[id] or {}
          table.insert(found[id], { title = title, path = "/lecture/" .. name .. "/index.qmd" })
        end
      end
    end
  end
  return found
end

function Pandoc(doc)
  local terms, blocks, current = pages_by_term(), pandoc.List(), nil
  local function close()
    local list = current and terms[current]
    if list then
      local line = pandoc.List({ pandoc.Str("登場するページ：") })
      for i, page in ipairs(list) do
        if i > 1 then line:insert(pandoc.Str("、")) end
        line:insert(pandoc.Link(page.title, page.path))
      end
      blocks:insert(pandoc.Div(pandoc.Para(line), pandoc.Attr("", { "term-pages" })))
    end
    current = nil
  end
  for _, block in ipairs(doc.blocks) do
    if block.t == "Header" and block.level <= 2 then
      close()
      if block.level == 2 then current = block.identifier end
    end
    blocks:insert(block)
  end
  close()
  doc.blocks = blocks
  return doc
end
