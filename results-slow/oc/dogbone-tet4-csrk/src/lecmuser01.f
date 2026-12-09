      SUBROUTINE LECMUSER01(IIN,IOUT,UPARAM,MAXUPARAM,NUPARAM,
     .                NUVAR,IFUNC,MAXFUNC,NFUNC,STIFINT,
     .                USERBUF)
      USE LAW_USER
      IMPLICIT NONE
      INTEGER IIN,IOUT,MAXUPARAM,NUPARAM,NUVAR,J,
     .        MAXFUNC,NFUNC,IFUNC(MAXFUNC)
      DOUBLE PRECISION   UPARAM(MAXUPARAM),STIFINT
      INTEGER UPERR
      TYPE(ULAWBUF) :: USERBUF
      NUPARAM = 2
      IF(NUPARAM.GT.MAXUPARAM)THEN
        WRITE(IOUT,*)' ** ERROR : NUPARAM GT MAXUPARAM'
        WRITE(IOUT,*)'      NUPARAM =',NUPARAM,
     .               ' MAXUPARAM =',MAXUPARAM
        CALL ARRET(2)
      ENDIF
C     USER PARAMETERS (one value per line)
      READ(IIN,*,IOSTAT=UPERR) (UPARAM(J), J = 1, NUPARAM)
      IF (UPERR.NE.0) THEN
        WRITE(IOUT,*)' ** ERROR : could not read ',NUPARAM,
     .     ' material property values from the /MAT/USER01 card'
        WRITE(IOUT,*)'    Provide ',NUPARAM,
     .     ' numeric values (one per line, or separated by'
        WRITE(IOUT,*)'    blanks) after the density line.'
        WRITE(IOUT,*)'    Expected properties (in order):'
        WRITE(IOUT,*)'      - YoungModulus'
        WRITE(IOUT,*)'      - PoissonRatio'
        CALL ARRET(2)
      END IF
C     NUMBER OF USER ELEMENT VARIABLES
      NUVAR = 19
      NFUNC = 0
      STIFINT = UPARAM(1)*(1.d0-UPARAM(2))/((1.d0+UPARAM(2))*(1.d0-2.d0*
     &UPARAM(2)))
      RETURN
      END
