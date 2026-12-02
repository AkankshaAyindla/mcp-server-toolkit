# Model Context Protocol Overview (synthetic demo document)

The Model Context Protocol (MCP) is an open standard for connecting AI
applications to external tools and data sources. An MCP server exposes
tools, resources, and prompts over JSON-RPC, usually on stdio or HTTP.

A client starts by sending an initialize request. The server replies with
its protocol version and capabilities. After that the client can list
tools and call them by name with JSON arguments.

Because the protocol is standardised, any MCP client can talk to any MCP
server. That interoperability is the main reason MCP became widely adopted
in 2025 and 2026.
