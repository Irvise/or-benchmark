      SUBROUTINE LUSER01 (
     1     NEL    ,NUPARAM,NUVAR   ,NFUNC   ,IFUNC   ,NPF    ,
     2     TF     ,TIME   ,TIMESTEP,UPARAM  ,RHO     ,VOLUME ,
     3     EINT   ,NGL    ,SOUNDSP ,VISCMAX ,UVAR    ,OFF     ,
     4     SIGY   ,PLA    ,USERBUF)

      USE LAW_USERSO
      IMPLICIT NONE
      INTEGER NEL, NUPARAM, NUVAR, NGL(NEL), IDX
      INTEGER NPF(*), NFUNC, IFUNC(NFUNC)
      DOUBLE PRECISION
     .   TIME,TIMESTEP,UPARAM(NUPARAM),
     .   RHO(NEL), VOLUME(NEL), EINT(NEL)
C     EINT is read-only for this interface: the engine adds the
C     internal-energy work increment after the user-law call.
      DOUBLE PRECISION TF(*)
      DOUBLE PRECISION SOUNDSP(NEL),VISCMAX(NEL)
      TYPE(ULAWINTBUF) :: USERBUF
      DOUBLE PRECISION UVAR(NEL,NUVAR)
      DOUBLE PRECISION OFF(NEL),PLA(NEL), SIGY(NEL)
C     working arrays
      DOUBLE PRECISION
     .    SOUNDSP0, RHO0,
     .    EPS_BTS(6), EPS_ETS(6),
     .    SIG_BTS(6), SIG_ETS(6),
     .    STATEV_BTS(13), STATEV_ETS(13),
     .    T, ALONG, SQRT2,
     .    PMU, SL, THIRD, ONE, BULKV,
     .    ACC_EPS(6)
      INTEGER J, PLAIDX, BRKIDX, DMGIDX, SIGYIDX, VMOD
      LOGICAL TEMPCHK
      SAVE TEMPCHK
C     The flags above only gate one-time diagnostics; they are not
C     part of the material state. No OpenMP directive is emitted:
C     Radioss owns task scheduling.
      DATA TEMPCHK /.TRUE./
      interface
         subroutine mfront_luser01_wrapper(
     .         sig_ets, soundsp, statev_ets,
     .         eps_bts, eps_ets, sig_bts,
     .         statev_bts, props, rho, T, dt)
     .       bind(c,name='openradioss_luser01_interface')
         use, intrinsic :: iso_c_binding, only: c_double
         implicit none
         real(kind=c_double), dimension(6), intent(out) :: sig_ets
         real(kind=c_double), intent(inout) :: soundsp
         real(kind=c_double), dimension(13), intent(out) :: statev_ets
         real(kind=c_double), dimension(6), intent(in) :: eps_bts
         real(kind=c_double), dimension(6), intent(inout) :: eps_ets
         real(kind=c_double), dimension(6), intent(in) :: sig_bts
         real(kind=c_double), dimension(13), intent(in) :: statev_bts
         real(kind=c_double), dimension(2), intent(in) :: props
         real(kind=c_double), intent(in), value :: rho
         real(kind=c_double), intent(in), value :: T
         real(kind=c_double), intent(in), value :: dt
         end subroutine mfront_luser01_wrapper
      end interface
      PLAIDX = 7
      BRKIDX = 0
      DMGIDX = 0
      SIGYIDX = 0
      SQRT2  = SQRT(2.D0)
      THIRD  = 1.D0/3.D0
      ONE    = 1.D0
      BULKV  = 0.D0
      VMOD   = 1
C     empty-FPS guard: checked on the first integrated element
C     only, then latched off (cheap sanity check for a global
C     Ismstr misconfiguration)
      ALONG  = UPARAM(1)*(1.d0-UPARAM(2))/((1.d0+UPARAM(2))*(1.d0-2.d0*U
     &PARAM(2)))
      BULKV = UPARAM(1)/(3.d0*(1.d0-2.d0*UPARAM(2)))
      DO IDX = 1,NEL
        SIG_BTS(1) = USERBUF%SIGOXX(IDX)
        SIG_BTS(2) = USERBUF%SIGOYY(IDX)
        SIG_BTS(3) = USERBUF%SIGOZZ(IDX)
        SIG_BTS(4) = USERBUF%SIGOXY(IDX)*SQRT2
        SIG_BTS(5) = USERBUF%SIGOZX(IDX)*SQRT2
        SIG_BTS(6) = USERBUF%SIGOYZ(IDX)*SQRT2
        RHO0       = USERBUF%RHO0(IDX)
        T          = USERBUF%TEMP(IDX)
        IF (TEMPCHK.AND.(IDX.EQ.1)) THEN
          TEMPCHK = .FALSE.
          IF ((T.NE.T).OR.(T.LE.0.D0)) THEN
            PRINT *,'** MFront/OpenRadioss warning: the'
            PRINT *,'   temperature is zero or unset. Laws'
            PRINT *,'   using the Temperature external'
            PRINT *,'   state variable will see T=0.'
            PRINT *,'   Define the initial temperature'
            PRINT *,'   (e.g. /HEAT) if your law uses T.'
          END IF
        END IF
        SOUNDSP0   = SOUNDSP(IDX)
        DO J = 1,13
          STATEV_BTS(J) = UVAR(IDX,J)
        END DO
        IF ((OFF(IDX).EQ.1).AND.(TIMESTEP.GT.0.D0)) THEN
          DO J = 1,6
            ACC_EPS(J) = UVAR(IDX,14 + J - 1)
          END DO
          DO J = 1,6
            EPS_BTS(J) = ACC_EPS(J)
          END DO
          EPS_ETS(1) = ACC_EPS(1)+USERBUF%DEPSXX(IDX)
          EPS_ETS(2) = ACC_EPS(2)+USERBUF%DEPSYY(IDX)
          EPS_ETS(3) = ACC_EPS(3)+USERBUF%DEPSZZ(IDX)
          EPS_ETS(4) = ACC_EPS(4)+USERBUF%DEPSXY(IDX)/SQRT2
          EPS_ETS(5) = ACC_EPS(5)+USERBUF%DEPSZX(IDX)/SQRT2
          EPS_ETS(6) = ACC_EPS(6)+USERBUF%DEPSYZ(IDX)/SQRT2
          DO J = 1,6
            UVAR(IDX,14 + J - 1) = EPS_ETS(J)
          END DO
          CALL MFRONT_LUSER01_WRAPPER(SIG_ETS, SOUNDSP0,
     .       STATEV_ETS, EPS_BTS, EPS_ETS, SIG_BTS, STATEV_BTS,
     .       UPARAM, RHO0, T, TIMESTEP)
        ELSE
          DO J = 1,6
            EPS_ETS(J) = UVAR(IDX,14 + J - 1)
          END DO
          DO J = 1,6
            SIG_ETS(J) = SIG_BTS(J)
          END DO
          DO J = 1,13
            STATEV_ETS(J) = STATEV_BTS(J)
          END DO
        ENDIF
        DO J = 1,6
          IF (SIG_ETS(J).NE.SIG_ETS(J)) THEN
            PRINT *,'** MFront/OpenRadioss error: NaN in'
            PRINT *,'   stress component ',J,' element ',IDX
            PRINT *,'   at cycle ',USERBUF%NCYCLE
            PRINT *,'   behaviour returned NaN stress. Check'
            PRINT *,'   the material parameters and the'
            PRINT *,'   deformation state.'
            CALL ARRET(2)
          END IF
        END DO
        IF ((VMOD.EQ.1).AND.(BULKV.GT.0.D0)) THEN
C         native volumetric correction: replace the
C         hydrostatic part of the returned stress by the
C         density-based pressure (matches the built-in
C         laws; overrides the law's own compressibility)
          PMU = BULKV*(ONE-RHO(IDX)/RHO0)
          SL = THIRD*(SIG_ETS(1)+SIG_ETS(2)+SIG_ETS(3))
          SIG_ETS(1) = SIG_ETS(1)-SL+PMU
          SIG_ETS(2) = SIG_ETS(2)-SL+PMU
          SIG_ETS(3) = SIG_ETS(3)-SL+PMU
        END IF
        USERBUF%SIGNXX(IDX) = SIG_ETS(1)
        USERBUF%SIGNYY(IDX) = SIG_ETS(2)
        USERBUF%SIGNZZ(IDX) = SIG_ETS(3)
        USERBUF%SIGNXY(IDX) = SIG_ETS(4)/SQRT2
        USERBUF%SIGNZX(IDX) = SIG_ETS(5)/SQRT2
        USERBUF%SIGNYZ(IDX) = SIG_ETS(6)/SQRT2
        IF (SOUNDSP0.GT.0) THEN
          SOUNDSP(IDX) = SOUNDSP0
        ELSE
          SOUNDSP(IDX) = SQRT(ALONG/RHO0)
        END IF
        VISCMAX(IDX) = 0.0
        IF (PLAIDX.GT.0) THEN
          USERBUF%DPLA(IDX) = STATEV_ETS(PLAIDX)
     .                      - STATEV_BTS(PLAIDX)
          PLA(IDX) = STATEV_ETS(PLAIDX)
        END IF
        IF (SIGYIDX.GT.0) THEN
          SIGY(IDX) = STATEV_ETS(SIGYIDX)
        ELSE
          SIGY(IDX) = 1.E30
        END IF
        DO J = 1,13
          UVAR(IDX,J) = STATEV_ETS(J)
        END DO
      END DO
      RETURN
      END
