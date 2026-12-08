"""The desks region: what a tab draws of the desks and hears from them.

``ref``
    The node the browser keeps, write only: it draws nothing.
``interactions``
    Everything that node says and hears, in the browser's words.
``feed``
    One arm per interaction. An event runs one op (:mod:`nuspace.web.ops.desks`),
    a store change ships the desks, the roles or the desk planes' titles again.

The wire contract is ``task-167/contract.md`` in Go.
"""
