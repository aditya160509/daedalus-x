# ruff: noqa: E501
"""The team's crest, redrawn as one-colour outlines from their own logo. One half is drawn; the other is its mirror.

python crest.py           prints the SVG
"""

HALF = """
<path d="M578 184C562 226 514 246 484 268 470 279 466 294 463 310 459 330 446 336 428 342 412 347 406 354 402 366L396 392 389 390 394 364C399 345 410 337 426 331 442 326 451 322 454 304 457 285 462 270 478 256 506 218 548 204 561 175Z"/>
<path d="M578 208C574 246 536 262 508 276 492 284 480 291 473 303 480 282 494 270 514 257 542 240 566 230 578 208Z"/>
<path d="M568 246C560 276 530 288 506 296 490 301 478 305 471 316 476 300 490 291 508 283 534 272 554 264 568 246Z"/>
<path d="M556 280C546 304 520 312 500 316 486 319 476 322 470 330 474 317 486 310 502 304 526 296 542 292 556 280Z"/>
<path d="M541 311C531 329 510 334 494 336 484 337 476 339 470 345 476 334 486 328 498 325 516 321 530 319 541 311Z"/>
<path d="M521 339C512 353 498 356 470 356 480 347 494 344 521 339Z"/>
<path d="M434 230H441V272H434ZM357 240H430V245H357ZM357 252H430V257H357Z"/>
<path d="M351 240H354.500V280H351Z"/>
<path fill="none" stroke="currentColor" stroke-width="6" d="M351 281C369 281 379 294 380 311"/>
<path d="M351 309C382 309 418 313 418 327 418 338 408 341 398 342V336C405 335 410 332 410 328 408 320 372 318 361 327 357 331 357 340 358 350L351 351Z"/>
<path d="M385 334H401L398 354C382 360 368 361 351 361V356C364 356 378 355 388 351Z"/>
<path fill="none" stroke="currentColor" stroke-width="7" d="M480 456V391Q480 378 493 378H535Q548 378 548 391V470"/>
<path fill="none" stroke="currentColor" stroke-width="6" d="M399 386 478 410M392 438 478 418"/>
<path fill="none" stroke="currentColor" stroke-width="7" d="M394 382 377 482Q373 500 351 500"/>
<path fill="none" stroke="currentColor" stroke-width="6" d="M351 486H376"/>
<path d="M404 471Q414 461 428 461H508L514 467H430Q418 467 410 474ZM396 487Q408 476 424 476H518V483H426Q412 483 402 492Z"/>
<path fill="none" stroke="currentColor" stroke-width="7" d="M351 517C384 517 388 503 424 503H536V479L518 455"/>
<path d="M351 374 354 391 362 385 358 395 374 400 358 405 362 415 354 409 351 427Z"/>
"""


def crest(box: str = "118 172 466 352") -> str:
    half = HALF.strip().replace("\n", "")
    return (
        f'<svg viewBox="{box}" fill="currentColor" aria-hidden="true"><g>{half}</g>'
        f'<g transform="translate(702 0) scale(-1 1)">{half}</g></svg>'
    )


if __name__ == "__main__":
    print(crest())
